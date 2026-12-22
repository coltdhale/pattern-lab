"""Prospective decisions and delayed, once-only credit for live behavior."""
import json
import random

from .live_features import identity
from .live_world import LiveWorld


class LiveDecisions:
    def __init__(self, db, pathways):
        self.db = db
        self.pathways = pathways
        self.world = LiveWorld(db)
        self.rng = random.Random(0)
        db.executescript("""
            CREATE TABLE IF NOT EXISTS live_decisions (
                id INTEGER PRIMARY KEY, stream TEXT, scope TEXT, state TEXT,
                action TEXT, options TEXT, parent INTEGER, evidence TEXT,
                skill INTEGER, feedback_id INTEGER, reward INTEGER);
            CREATE TABLE IF NOT EXISTS live_role_credit (
                scope TEXT, relation TEXT, slot INTEGER, total REAL, weight REAL,
                gain REAL, PRIMARY KEY(scope,relation,slot));
            CREATE TABLE IF NOT EXISTS live_credit (
                scope TEXT, action TEXT, feature TEXT, value REAL, weight REAL,
                gain REAL, PRIMARY KEY(scope,action,feature));
        """)

    def estimate(self, scope, action, nodes):
        """A local specialist must improve on its parent on future rated decisions."""
        keys = list(dict.fromkeys(nodes))
        marks = ','.join('?' for _ in range(len(keys)+1))
        records = self.db.execute(f"""SELECT feature,value,weight,gain FROM live_credit
            WHERE scope=? AND action=? AND feature IN ({marks})""", (scope, action, '', *keys))
        stats = {name: (value, weight, gain) for name, value, weight, gain in records}
        total, support, _ = stats.get('', (0., 0., 0.))
        base = total / (1 + support)
        forecasts = {}
        numerator, denominator = base, 1.
        for node in keys:
            total, weight, gain = stats.get(node, (0., 0., 0.))
            forecasts[node] = (base + total) / (1 + weight)
            if gain > 0:
                numerator += gain * forecasts[node]
                denominator += gain
        return dict(base=base, estimates=forecasts, value=numerator/denominator,
                    support=support)

    def bind(self, scope, options, estimates, firings):
        """Compare selecting a bound variable with choosing its literal name."""
        for firing in firings:
            if not firing.name.startswith('roles/'):
                continue
            for slot, token in enumerate(firing.inputs):
                if token not in options:
                    continue
                row = self.db.execute("""SELECT total,weight,gain FROM live_role_credit
                    WHERE scope=? AND relation=? AND slot=?""", (scope, firing.name, slot)).fetchone()
                total, weight, gain = row or (0., 0., 0.)
                entry = estimates[token]
                literal = entry.setdefault('literal', entry['value'])
                bound = (total + literal) / (1 + weight)
                entry.setdefault('bindings', []).append((firing.name, slot, bound))
                if gain > entry.get('binding_gain', 0.):
                    entry.update(value=bound, binding_gain=gain, selected_role=(firing.name, slot))

    def learn_roles(self, scope, trace, reward):
        for relation, slot, predicted in trace.get('bindings', ()):
            gain = (trace['literal'] - reward)**2 - (predicted - reward)**2
            self.db.execute("""INSERT INTO live_role_credit VALUES (?,?,?,?,1,?)
                ON CONFLICT(scope,relation,slot) DO UPDATE SET
                total=.95*total+excluded.total,weight=.95*weight+1,gain=.95*gain+excluded.gain""",
                            (scope, relation, slot, reward, gain))

    def choose(self, item, working, candidates, threshold, margin, last_sent, cooldown, now):
        options = item.get('actions') or []
        domain = 'actions' if options else working['domain']
        scope = json.dumps([item.get('goal'), domain])
        state = identity([item.get(k) for k in ('image', 'text', 'symbols', 'sensors')]
                         + [sorted(options)])
        nodes = working['nodes']
        previous = working.pop('previous_decision', None)
        parent = None
        continuation = None
        if options and previous and previous['scope'] == scope:
            parent = previous['id']
            self.world.link(previous, state)
            prior_skill = previous['skill']
            if prior_skill and prior_skill[2]:
                if prior_skill[1] == state:
                    continuation = prior_skill[2]
                else:
                    self.db.execute('UPDATE live_skills SET failures=failures+1 WHERE id=?', (prior_skill[0],))

        if options:
            estimates = {a: self.estimate(scope, a, nodes) for a in options}
            self.bind(scope, options, estimates, working['selected'])
            action, plan = self.world.plan(scope, state, options,
                                            {a: e['value'] for a, e in estimates.items()}, self.rng, continuation)
            selected = estimates[action]
            selected['world'] = {k: plan[action][k] for k in ('recent', 'mean', 'value')}
            strategy = 'planner'
            reason = 'acted'
            winner = None
            skill = plan[action]['skill']
        else:
            plan = {}
            skill = None
            action = 'wait'
            selected = self.estimate(scope, action, nodes)
            strategy = 'wait'
            reason = 'no_candidate'
            winner = None
            # Keep the original text ranking in the absence of explicit feedback.
            for candidate in candidates:
                proposal = 'say/' + candidate['text']
                evidence = self.estimate(scope, proposal, [*nodes, 'source/' + candidate['source']])
                # Explicit outcomes gradually supersede the text forecast as a decision signal.
                support = evidence['support']
                usefulness = (1 + evidence['value']) / 2
                candidate['score'] = (candidate['score'] + support * usefulness) / (1 + support)
                candidate['credit'] = evidence
            by_text = {}
            for candidate in candidates:
                if candidate['score'] > by_text.get(candidate['text'], {}).get('score', -1):
                    by_text[candidate['text']] = candidate
            ranked = sorted(by_text.values(), key=lambda c: c['score'], reverse=True)
            if ranked:
                best = ranked[0]
                second = ranked[1]['score'] if len(ranked) > 1 else 0.
                if best['score'] < threshold * (1 + selected['value']):
                    reason = 'below_threshold'
                elif best['score'] - second < margin:
                    reason = 'ambiguous'
                elif now - last_sent.get(best['text'], -1e9) < cooldown:
                    reason = 'cooldown'
                else:
                    winner = best
                    selected = winner['credit']
                    action = 'say/' + winner['text']
                    strategy = winner['source']
                    reason = 'emitted'

        ident = item['id']
        if options:
            self.world.visit(scope, state, action)
        self.db.execute("""INSERT INTO live_decisions
            (id,stream,scope,state,action,options,parent,evidence,skill) VALUES (?,?,?,?,?,?,?,?,?)""",
                        (ident, item['stream'], scope, state, action, json.dumps(options), parent,
                         json.dumps(selected), skill[0] if skill else None))
        decision_state = dict(id=ident, scope=scope, action=action, state=state, skill=skill)
        receipt = dict(decision_id=ident, observation_id=ident, stream=item['stream'],
                       action=action, decision=reason,
                       strategy=strategy, expected_reward=selected.get('world', selected)['value'],
                       alternatives=plan, skill=skill[0] if skill else None,
                       role=selected.get('selected_role'))
        return receipt, winner, decision_state

    def history(self, ident):
        history = []
        while ident is not None and len(history) < self.world.budget:
            state, action, parent, reward = self.db.execute(
                'SELECT state,action,parent,reward FROM live_decisions WHERE id=?', (ident,)).fetchone()
            if history and reward is not None:
                break
            history.append((state, action))
            ident = parent
        return list(reversed(history))

    def feedback(self, stream, ident, reward, record):
        if type(reward) is not int or reward not in (-1, 1):
            raise ValueError('expected a reward of -1 or 1')
        with self.db:
            # Claim first so concurrent retries see the committed receipt.
            changed = self.db.execute("""UPDATE live_decisions SET reward=?
                WHERE id=? AND stream=? AND reward IS NULL""", (reward, ident, stream)).rowcount
            row = self.db.execute("""SELECT scope,state,action,options,evidence,skill,feedback_id,reward
                FROM live_decisions WHERE id=? AND stream=?""", (ident, stream)).fetchone()
            if row is None:
                raise KeyError('unknown decision for stream')
            scope, state, action, options, evidence, skill, feedback_id, old_reward = row
            if not changed:
                if old_reward != reward:
                    raise ValueError('decision already rated differently')
                payload = self.db.execute('SELECT payload FROM live_events WHERE id=?', (feedback_id,)).fetchone()[0]
                return dict(id=feedback_id, type='live_feedback', **json.loads(payload)), False

            trace = json.loads(evidence)
            progress = 0.
            options = json.loads(options)
            if options:
                self.learn_roles(scope, trace, reward)
                error, progress = self.world.rate(scope, state, action, reward, trace['world'])
            baseline_loss = (trace['base'] - reward)**2
            gains = {}
            for node, estimate in {'': trace['base'], **trace['estimates']}.items():
                gain = baseline_loss - (estimate - reward)**2
                self.db.execute("""INSERT INTO live_credit VALUES (?,?,?,?,1,?)
                    ON CONFLICT(scope,action,feature) DO UPDATE SET
                    value=.95*value+excluded.value, weight=.95*weight+1, gain=.95*gain+excluded.gain""",
                                (scope, action, node, reward, gain))
                if node:
                    gains[node] = gain
                    self.pathways.attention.credit(node, gain, progress)
                    if node.startswith('pair/'):
                        pair = int(node.split('/')[1])
                        self.db.execute('''INSERT INTO pathway_returns VALUES (?,?,1)
                            ON CONFLICT(id) DO UPDATE SET gain=.95*gain+excluded.gain,
                            weight=.95*weight+1''', (pair, gain))
                        self.db.execute('''UPDATE pathway_usage SET archived=0
                            WHERE id=? AND EXISTS(SELECT 1 FROM pathway_returns
                            WHERE id=? AND gain>0)''', (pair, pair))

            learned_skill = None
            if options:
                if reward > 0:
                    learned_skill = self.world.consolidate(scope, self.history(ident))
                else:
                    if skill is not None:
                        self.db.execute('UPDATE live_skills SET failures=failures+1 WHERE id=?', (skill,))
                    if len(options) > 1:
                        self.db.execute('INSERT INTO live_reflection VALUES (?,?)', (ident, error))
            # Seek specializations when a general expectation is contradicted.
            expected = trace.get('world', trace)['value']
            if reward * expected <= 0:
                reusable = [name for name in gains if not name.startswith('source/')]
                self.pathways.memory.remember(reusable, abs(reward - expected))
            event = record('live_feedback', dict(stream=stream, decision_id=ident, action=action,
                           reward=reward, expected_reward=expected, gains=gains,
                           learned_skill=learned_skill), commit=False)
            self.db.execute('UPDATE live_decisions SET feedback_id=? WHERE id=?', (event['id'], ident))
            return event, True

    def status(self):
        return {name: self.db.execute(f'SELECT count(*) FROM {table}').fetchone()[0]
                for name, table in (('decisions','live_decisions'), ('transitions','live_edges'),
                                    ('skills','live_skills'), ('roles','live_role_credit'), ('pending_reflection','live_reflection'),
                                    ('transform_hypotheses','live_transforms'))}
