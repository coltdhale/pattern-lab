"""Interruptible plans, reusable subroutines and observed milestone credit.

A plan is a forecast. Only a new observation can settle a predicted change.
The option library is independent of rewards and exact episode identities.
"""
import json

from .effect_traces import EffectTraces
from .live_features import identity
from .prerequisites import fields


def anchor(item):
    """Use the same spatial projection as the learned transition index."""
    point = (item.get('sensors') or [])[:2]
    return identity(point if len(point) == 2 else [point, item.get('image'), item.get('symbols')])


def witnessed(condition, item):
    kind, *args = condition
    if kind == 'available':
        return args[0] in item['actions']
    if kind == 'position':
        sensors = item.get('sensors') or []
        return list(sensors[:2]) == args if len(sensors) >= 2 else None
    if kind == 'direction':
        index, start, positive = args
        readings = item.get('sensors') or []
        if index >= len(readings):
            return None
        return readings[index] > start if positive else readings[index] < start
    if kind == 'field':
        role, wanted, *polarity = args
        observed = fields(item.get('symbols'))
        if role not in observed:
            return None
        return (observed[role] == wanted) == (not polarity or polarity[0])
    return None  # terminal decisions are graded by actual feedback


class Intentions:
    def __init__(self, db, discount):
        self.db = db
        self.discount = discount
        self.effects = EffectTraces(db)
        db.executescript("""
            CREATE TABLE IF NOT EXISTS live_intentions (
                stream TEXT, scope TEXT, target TEXT, action TEXT,
                followed INTEGER, decision INTEGER, PRIMARY KEY(stream,scope));
            CREATE TABLE IF NOT EXISTS intent_strategies (
                scope TEXT, strategy TEXT, episodes INTEGER, total REAL,
                PRIMARY KEY(scope,strategy));
            CREATE TABLE IF NOT EXISTS intent_links (
                stream TEXT, start TEXT, action TEXT, target TEXT,
                mass REAL, success REAL, error REAL,
                PRIMARY KEY(stream,start,action,target)) WITHOUT ROWID;
            CREATE TABLE IF NOT EXISTS intent_options (
                id INTEGER PRIMARY KEY, stream TEXT, start TEXT, target TEXT,
                action TEXT, expected TEXT, child INTEGER, depth INTEGER,
                uses INTEGER, successes INTEGER, failures INTEGER,
                UNIQUE(stream,start,target,action,expected,child));
            CREATE TABLE IF NOT EXISTS intent_stats (
                stream TEXT PRIMARY KEY, milestones INTEGER, interruptions INTEGER);
            CREATE TABLE IF NOT EXISTS intent_progress (
                decision INTEGER PRIMARY KEY, observed INTEGER);
        """)

    def reset(self, stream):
        self.db.execute('DELETE FROM live_intentions WHERE stream=?', (stream,))
        self.db.execute('DELETE FROM effect_history WHERE stream=?', (stream,))

    def effect(self, decision, effect):
        return self.effects.effect(decision, effect)

    def _observe(self, stream, old, item):
        """Settle the last forecast once, even after an interruption."""
        trail = old['trail']
        if not trail:
            return None
        last = trail[-1]
        result = witnessed(last['expected'], item)
        if result is None:
            return None
        self.db.execute('INSERT OR IGNORE INTO intent_progress VALUES (?,?)',
                        (last['decision'], int(result)))
        self._credit(stream, [last], identity(last['expected']), result)
        if result and witnessed(old['condition'], item):
            # A milestone owns one vote, apportioned over only those steps
            # which targeted it. Keep its final transition distinct if it
            # forecast a different local change.
            target = identity(old['condition'])
            if len(trail) > 1:
                self._credit(stream, trail[:-1], target, True)
            self._compress(stream, target, trail)
            self._count(stream, milestone=1)
            trail.clear()
        elif not result:
            # A failed local forecast interrupts the sequence. Its preceding
            # confirmed changes remain valid, even on a failed task.
            if last['option']:
                self.db.execute('UPDATE intent_options SET failures=failures+1 WHERE id=?',
                                (last['option'],))
            trail.clear()
        return result

    def _credit(self, stream, trail, target, success):
        """Normalize discounted eligibility per observed effect, never per replay."""
        decay = self.discount * .9
        weights = [decay**i for i in range(len(trail))]
        total = sum(weights)
        for step, share in zip(reversed(trail), weights):
            mass = share / total
            delta = int(success) - step['confidence']
            self.db.execute("""INSERT INTO intent_links VALUES (?,?,?,?,?,?,?)
                ON CONFLICT(stream,start,action,target) DO UPDATE SET
                mass=.99*mass+excluded.mass,success=.99*success+excluded.success,
                error=.99*error+excluded.error""",
                (stream, step['start'], step['action'], target,
                 mass, mass*int(success), mass*delta))

    def _compress(self, stream, target, trail):
        """Intern suffixes so any proven subroutine can be a child and a root."""
        child = 0
        for depth, step in enumerate(reversed(trail), 1):
            child, = self.db.execute("""INSERT INTO intent_options
                (stream,start,target,action,expected,child,depth,uses,successes,failures)
                VALUES (?,?,?,?,?,?,?,0,1,0)
                ON CONFLICT(stream,start,target,action,expected,child) DO UPDATE SET
                successes=successes+1 RETURNING id""",
                (stream, step['start'], target, step['action'], json.dumps(step['expected']),
                 child, depth)).fetchone()

    def _count(self, stream, milestone=0, interruption=0):
        self.db.execute("""INSERT INTO intent_stats VALUES (?,?,?)
            ON CONFLICT(stream) DO UPDATE SET milestones=milestones+excluded.milestones,
            interruptions=interruptions+excluded.interruptions""", (stream, milestone, interruption))

    def _options(self, stream, start, target, menu, preferred, budget):
        rows = self.db.execute("""SELECT id,action,expected,child,depth,successes,failures
            FROM intent_options WHERE stream=? AND start=? AND target=?
            ORDER BY (id=?) DESC,successes-failures DESC,depth,id LIMIT ?""",
            (stream, start, target, preferred, budget))
        for ident, action, expected, child, depth, wins, losses in rows:
            if action not in menu or wins <= max(1, losses):
                continue
            confidence = wins / (wins + losses + 1)
            yield dict(option=ident, action=action, expected=json.loads(expected),
                       child=child, remaining=depth, confidence=confidence)

    def prepare(self, item, scope, proposal, budget):
        """Replan from the new frame. A stored path is never a command queue."""
        stream, menu = item['stream'], item['actions']
        row = self.db.execute('SELECT target,followed FROM live_intentions WHERE stream=? AND scope=?',
                              (stream, scope)).fetchone()
        old = json.loads(row[0]) if row else None
        if not isinstance(old, dict):  # previous releases stored a tuple
            old = None
        if not item.get('goal') or (proposal and proposal.get('masked')):
            self.db.execute('DELETE FROM live_intentions WHERE stream=? AND scope=?', (stream, scope))
            return None
        progress = None
        if old and row[1]:
            progress = self._observe(stream, old, item)
        status = 'started'
        if proposal and proposal.get('effects'):
            strategy = identity([proposal['relations'], proposal['final_action']])
            bindings = proposal['bindings']
            condition = proposal['condition']
            route = list(zip(proposal['actions'], proposal['effects']))
            confidence = max(0., min(1., proposal['estimate']))
            evidence = proposal['support']
        elif old and progress and old['tail'] and old['age'] < old['expiry']:
            # A brief absence of a fresh proposal can occur after a stream
            # switch. Only resume if all source bindings still agree.
            current = fields(item.get('symbols'))
            if any(current.get(k) != v for k,v in old['bindings'].items()):
                self.db.execute('DELETE FROM live_intentions WHERE stream=? AND scope=?', (stream,scope))
                return None
            strategy, bindings = old['strategy'], old['bindings']
            condition, route = old['condition'], old['tail']
            confidence, evidence = old['confidence'] * self.discount, old['support']
            status = 'resumed'
        else:
            if old:
                self._count(stream, interruption=1)
                self.db.execute('DELETE FROM live_intentions WHERE stream=? AND scope=?', (stream,scope))
            return None
        same = bool(old and old['bindings'] == bindings and old['strategy'] == strategy)
        continuing = same and old['condition'] == condition
        age = old['age'] + 1 if continuing else 1
        expiry = old['expiry'] if continuing else max(4, 2 * len(route) + 2)
        if old and status != 'resumed':
            if not continuing or progress is False or age > expiry:
                status = 'replanned'
            elif not row[1]:
                status = 'resumed'
            else:
                status = 'continued'
        continued = continuing and progress is True and age <= expiry
        trail = old['trail'] if continued else []
        if age > expiry:
            # Suspend stale plans. A new proposal can restart on a later tick.
            self._count(stream, interruption=1)
            self.db.execute('DELETE FROM live_intentions WHERE stream=? AND scope=?', (stream,scope))
            return None
        start, target = anchor(item), identity(condition)
        preferred = old['child'] if continued else 0
        learned = list(self._options(stream, start, target, menu, preferred, min(budget,16)))
        action, expected = route[0]
        if action not in menu:
            if not learned:
                self.db.execute('DELETE FROM live_intentions WHERE stream=? AND scope=?', (stream,scope))
                return None
            confidence = 0.
        candidate = dict(action=action, expected=expected, child=0, option=None,
                         confidence=confidence, remaining=len(route))
        for option in learned:
            # A stronger estimate or a shorter reliable sequence may replace
            # the proposed route. Check each child again after its predecessor.
            if (action not in menu or option['action'] == action and option['expected'] == expected or
                    option['confidence']/option['remaining'] > confidence/len(route)):
                candidate = option
                break
        action, expected = candidate['action'], candidate['expected']
        confidence = candidate['confidence']
        if candidate['option'] and (action != route[0][0] or expected != route[0][1]):
            status = 'replanned'
            route = []  # cannot inherit a different plan's predicted suffix
        prediction = self.db.execute("""SELECT mass,success,error FROM intent_links
            WHERE stream=? AND start=? AND action=? AND target=?""",
            (stream, start, action, identity(expected))).fetchone()
        if prediction:
            n, hits, error = prediction
            confidence = (confidence + hits) / (1 + n)
            confidence = min(1., max(0., confidence + error/(2+n)))
        # Each independent terminal result contributes at most one strategy
        # vote. Local effects can still be reliable after a terminal failure.
        n, total = self.db.execute("""SELECT episodes,total FROM intent_strategies
            WHERE scope=? AND strategy=?""", (scope, strategy)).fetchone() or (0, 0.)
        confidence *= 1 + min(0., total / (2+n)) / 2
        if progress is False:
            confidence *= .5
        return dict(candidate, status=status, strategy=strategy, bindings=bindings,
                    condition=condition, tail=route[1:], support=evidence, confidence=confidence,
                    continued=continued, progress=progress, age=age, expiry=expiry, start=start,
                    alternatives=len(learned), trail=trail,
                    root=old.get('root') if old else None)

    def issue(self, item, scope, intention, action, selected, plan):
        followed = action == intention['action']
        stream = item['stream']
        if followed:
            self._count(stream)
            if not intention['root']:
                intention['root'] = intention['strategy']
            if intention['option']:
                self.db.execute('UPDATE intent_options SET uses=uses+1 WHERE id=?',
                                (intention['option'],))
            intention['trail'].append(dict(
                decision=item['id'], start=intention['start'], action=action,
                expected=intention['expected'], confidence=intention['confidence'],
                option=intention['option']))
            intention['trail'] = intention['trail'][-64:]
        else:
            self._count(stream, interruption=1)
            intention['trail'].clear()
        self.db.execute("""INSERT OR REPLACE INTO live_intentions VALUES (?,?,?,?,?,?)""",
                        (stream, scope, json.dumps(intention), intention['action'], int(followed), item['id']))
        if intention['root']:
            selected['intent_strategy'] = intention['root']
        return dict(action=intention['action'], followed=followed,
                    status=intention['status'] if followed else 'interrupted',
                    option=intention['option'], remaining=intention['remaining'],
                    age=intention['age'], confidence=intention['confidence'],
                    progress=intention['progress'], alternatives=intention['alternatives'],
                    depth=intention['remaining'] + int(intention['condition'][0] != 'terminal'),
                    bonus=plan[intention['action']].get('intention_bonus', 0.))

    def finish(self, stream, scope, ident, outcome):
        self.db.execute('DELETE FROM live_intentions WHERE stream=? AND scope=? AND decision<=?',
                        (stream, scope, ident))
        self.db.execute('DELETE FROM effect_history WHERE stream=? AND decision<=?', (stream, ident))
        if outcome and self.db.execute('SELECT 1 FROM intent_stats LIMIT 1').fetchone():
            # Executed once inside the first terminal feedback transaction.
            # Find the first actually pursued plan even if it was later lost.
            row = self.db.execute("""WITH RECURSIVE path(id,parent,evidence) AS (
                    SELECT id,parent,evidence FROM live_decisions WHERE id=?
                    UNION ALL
                    SELECT d.id,d.parent,d.evidence FROM live_decisions d JOIN path p ON d.id=p.parent)
                SELECT json_extract(evidence,'$.intent_strategy') FROM path
                WHERE json_extract(evidence,'$.intent_strategy') IS NOT NULL ORDER BY id LIMIT 1""",
                (ident,)).fetchone()
            if row:
                self.db.execute("""INSERT INTO intent_strategies VALUES (?,?,1,?)
                    ON CONFLICT(scope,strategy) DO UPDATE SET episodes=episodes+1,total=total+excluded.total""",
                                (scope, row[0], outcome))
        self.db.execute('DELETE FROM intent_progress WHERE decision<(SELECT min(id) FROM live_decisions)')

    def summary(self):
        options, compounds, uses = self.db.execute("""SELECT count(*),count(*) FILTER(WHERE child>0),
            coalesce(sum(uses),0) FROM intent_options""").fetchone()
        strategies, episodes = self.db.execute("""SELECT count(*),coalesce(sum(episodes),0)
            FROM intent_strategies""").fetchone()
        milestones, interruptions = self.db.execute("""SELECT coalesce(sum(milestones),0),
            coalesce(sum(interruptions),0) FROM intent_stats""").fetchone()
        forecasts, matches = self.db.execute("""SELECT coalesce(sum(forecasts),0),coalesce(sum(matches),0)
            FROM effect_totals""").fetchone()
        return dict(options=options, compounds=compounds, reuses=uses, strategies=strategies,
                    episodes=episodes, milestones=milestones, interruptions=interruptions,
                    forecasts=forecasts, matches=matches)
