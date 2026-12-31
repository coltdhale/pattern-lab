"""Ground a terminal role relation in earlier, directed, observed changes.

This learner has no simulator imports. Its two spatial channels are the same
ones used for episodic search. All action names, fields and bindings are data.
"""
from collections import Counter, defaultdict, deque
from itertools import combinations
import json
import math

from .episodic import EpisodicMemory
from .sensorimotor import Sensorimotor, Step


def fields(symbols):
    """Ambiguous bindings are unsuitable for variable substitution."""
    roles = defaultdict(set)
    for role, value in EpisodicMemory.terms(symbols):
        roles[role].add(value)
    return {role: next(iter(values)) for role, values in roles.items() if len(values) == 1}


def pairs(frame):
    return {pair for pair in combinations(sorted(frame)[:16], 2)
            if frame[pair[0]] == frame[pair[1]]}


class Prerequisites:
    """A derived index over observations and the learner's own settled receipts."""

    def __init__(self, db, *, discover=False):
        self.db = db
        self.discover = discover
        self.offers = defaultdict(Counter)
        db.execute('''CREATE TABLE IF NOT EXISTS episode_endings (
            id INTEGER PRIMARY KEY, stream TEXT, scope TEXT, action TEXT, success INTEGER)''')
        self.cursor = 0
        self.last_ending = 0
        self.roles = Counter()
        self.totals = Counter()
        self.copies = Counter()
        self.examples = defaultdict(set)
        self.edges = defaultdict(lambda: defaultdict(Counter))
        self.enables = defaultdict(Counter)
        self.changes = Counter()
        self.ends = defaultdict(list)
        self.witnesses = defaultdict(lambda: deque(maxlen=32))
        self.senses = 'off'
        self.physical = Sensorimotor(self.operation_history)

    def operation_history(self, action):
        """Stream only prior observations up to the current planning cursor."""
        for ident, sensors, a, b, menu in self.db.execute('''
                SELECT t.source,a.sensors,a.symbols,b.symbols,ma.actions FROM episode_transitions t
                JOIN episode_observations a ON a.id=t.source
                JOIN episode_observations b ON b.id=t.target AND a.stream=b.stream
                JOIN episode_menus ma ON ma.id=a.id JOIN episode_menus mb ON mb.id=b.id
                WHERE t.action=? AND t.rowid<=? AND a.stream='playground' ''', (action, self.cursor)):
            values = json.loads(sensors) or ()
            if len(values) >= 2 and action in json.loads(menu):
                yield ident, values, fields(json.loads(a)), fields(json.loads(b))

    def update(self):
        # Old observations are joined to *existing* feedback, never to labels
        # imported from an evaluator. A retained ending survives receipt expiry.
        with self.db:
            self.db.execute('''INSERT OR IGNORE INTO episode_endings
                SELECT d.id,d.stream,d.scope,d.action,d.success FROM live_decisions d
                JOIN episode_observations o ON o.id=d.id AND o.stream=d.stream
                WHERE d.id>? AND d.terminal=1 AND d.success IS NOT NULL''', (self.last_ending,))
        for ident, stream, scope, action, success, raw in self.db.execute('''
                SELECT e.id,e.stream,e.scope,e.action,e.success,o.symbols
                FROM episode_endings e JOIN episode_observations o ON e.id=o.id
                WHERE e.id>? ORDER BY e.id''', (self.last_ending,)):
            self.last_ending = ident
            ending = (ident, action, success, fields(json.loads(raw)))
            self.ends[stream, scope].append(ending)
            if success:
                self.witnesses[stream, scope].append(ending)
        oldest = self.db.execute('SELECT coalesce(max(rowid),0) FROM episode_transitions').fetchone()[0] - self.physical.capacity
        for row in self.db.execute('''
                SELECT t.rowid,a.stream,t.action,a.symbols,b.symbols,a.sensors,b.sensors,
                       ma.actions,mb.actions,t.source,t.target FROM episode_transitions t
                JOIN episode_observations a ON a.id=t.source
                JOIN episode_observations b ON b.id=t.target AND a.stream=b.stream
                LEFT JOIN episode_menus ma ON ma.id=a.id LEFT JOIN episode_menus mb ON mb.id=b.id
                WHERE t.rowid>? ORDER BY t.rowid''', (self.cursor,)):
            self.cursor, stream, action, a, b, x, y, old_menu, new_menu, source, target_id = row
            old, new = fields(json.loads(a)), fields(json.loads(b))
            self.totals[stream, action] += 1
            self.roles.update((stream, role) for role in old)
            for role in old.keys() | new.keys():
                if old.get(role) == new.get(role):
                    continue
                self.changes[stream, role] += 1
                if role in new:
                    for src, value in old.items():
                        if new[role] == value:
                            key = stream, action, src, role
                            self.copies[key] += 1
                            if len(self.examples[key]) < 2:
                                self.examples[key].add(value)
            before, after = tuple(json.loads(x) or ()), tuple(json.loads(y) or ())
            origin, target = before[:2], after[:2]
            if len(origin) == len(target) == 2:
                self.edges[stream, origin][action][target] += 1
                prior = frozenset(json.loads(old_menu)) if old_menu else frozenset()
                following = frozenset(json.loads(new_menu)) if new_menu else frozenset()
                if (self.senses != 'off' and stream == 'playground' and self.cursor > oldest
                        and prior and following and action in prior):
                    self.physical.record(Step(source, target_id, action, before, after,
                                              old, new, prior, following))
                if self.discover and old_menu:
                    self.offers[stream, origin].update(prior)
                if origin == target and old_menu and new_menu:
                    for enabled in following - prior:
                        self.enables[stream, enabled][action] += 1

    def endings(self, stream, scope):
        """Keep a bounded sample of demonstrations during long failure runs.

        Include failures with the same terminal control as retained examples.
        Unrelated timeouts cannot erase the evidence or hide contradictions.
        """
        recent = self.ends[stream, scope][-256:]
        if self.senses != 'active' or stream != 'playground' or not recent:
            return recent
        older = [r for r in self.witnesses[stream,scope] if r[0] < recent[0][0]]
        if not older:
            return recent
        controls = {r[1] for r in older}
        failures = [r for r in self.ends[stream,scope] if older[0][0] <= r[0] < recent[0][0]
                    and not r[2] and r[1] in controls]
        return sorted(older + failures[-256:]) + recent

    def unresolved(self, item, marks, route_to):
        """Revisit a blocked operation from a demonstrated multi-example goal.

        Infer the needed direction from a checked predictor. No channel,
        direction, activity or target level is intrinsically preferable.
        """
        if item.get('reset_context') or not self.physical.steps:
            return
        stream = item['stream']
        values = tuple(item['sensors'])
        previous = self.physical.steps[-1].after
        best = None
        for (owner, scope), wins in self.witnesses.items():
            if owner != stream or len(wins) < 2:
                continue
            examples = [row[3] for row in wins if row[1] == wins[-1][1]]
            for left, right in sorted(set.intersection(*(pairs(f) for f in examples))):
                if len({f[left] for f in examples}) < 2:
                    continue
                cue, dest = sorted((left,right), key=lambda k:
                    (self.changes[stream,k]/max(1,self.roles[stream,k]), k))
                _, op, source = self.transfer(stream, dest, True, cue)
                if not op:
                    continue
                split = self.physical.transfer(op, source, dest)
                if not split:
                    continue
                _, i, cutoff, high = split.test
                if i < 2 or i >= len(values) or (values[i] >= cutoff) == high:
                    continue
                if i < len(previous) and (values[i]-previous[i])*(1 if high else -1) > 0:
                    continue
                plan = self.physical.alternative((values, marks, item['actions']), split.test, route_to)
                if not plan:
                    continue
                probability, controls = plan[:2]
                gain = (split.likely-split.unlikely)*math.sqrt(probability)
                if gain > 0 and controls and (not best or gain > best['bonus']):
                    best = dict(first=controls[0], option=op, hops=len(controls),
                                trials=split.support, bonus=gain)
        return best

    def opportunity(self, item, budget=64):
        """Look for an observed, less tried option elsewhere during free exploration."""
        if not self.discover or item.get('goal') or len(item.get('sensors') or []) < 2:
            return None
        self.update()
        stream, menu = item['stream'], item['actions']
        origin = tuple(item['sensors'][:2])
        best = None
        if stream == 'playground' and self.senses == 'active':
            # A forecast can remain worth testing many decisions after an
            # assignment ended. Compare it with ordinary local exploration.
            routes = {}
            def route_to(site):
                if site not in routes:
                    routes[site] = self.path(stream, origin, site, menu, budget, predictions=True)
                return routes[site]
            marks = fields(item['symbols'])
            best = self.unresolved(item, marks, route_to)
            tried = set()
            for (s, operation, src, dest), count in self.copies.most_common():
                if (s != stream or count < 3 or (operation, dest) in tried
                        or len(self.examples[s, operation, src, dest]) < 2):
                    continue
                tried.add((operation, dest))
                if self.totals[s, operation] - count < 3:
                    continue
                tip = self.physical.question(item, marks, operation, src, dest, route_to)
                if tip and (best is None or tip['bonus'] > best['bonus']):
                    best = tip
                if len(tried) >= 4:
                    break
        local = self.edges.get((stream, origin), {})
        least = min((sum(local.get(a, {}).values()) for a in menu), default=0)
        if not least:
            return best
        queue = deque([(origin, None, 0, 1.)])
        visited = {origin}
        while queue:
            point, first, hops, confidence = queue.popleft()
            key = stream, point
            transitions = self.edges.get(key, {})
            if hops:
                visits = sum(sum(targets.values()) for targets in transitions.values())
                for option, available in sorted(self.offers.get(key, {}).items()):
                    trials = sum(transitions.get(option, {}).values())
                    if trials >= least:
                        continue
                    # Use the best opportunity per site. A long menu does not
                    # get a larger vote just for having more entries.
                    gain = 1/math.sqrt(1+trials) - 1/math.sqrt(1+least)
                    bonus = gain * confidence * available / visits / hops
                    if best is None or bonus > best['bonus']:
                        best = dict(first=first, option=option, hops=hops, trials=trials, bonus=bonus)
            for action, targets in sorted(transitions.items()):
                if not hops and action not in menu:
                    continue
                dest, hits = targets.most_common(1)[0]
                if dest in visited or len(visited) >= budget:
                    continue
                visited.add(dest)
                support = confidence * hits / sum(targets.values())
                queue.append((dest, first or action, hops+1, support))
        return best

    @staticmethod
    def contrast(pair, example, failures, frame):
        """A local hypothesis only. Do not extrapolate a single binding to new values."""
        a, b = pair
        value = example[a]
        if value not in (frame.get(a), frame.get(b)):
            return None
        for ident, failed in reversed(failures):
            if a not in failed or b not in failed or failed[a] == failed[b]:
                continue
            # At least one endpoint stayed fixed, and no other observed field
            # changed. Confounded examples cannot establish a contrast.
            if (value in (failed[a], failed[b]) and example.keys() == failed.keys()
                    and all(example[k] == failed[k] for k in example if k not in pair)):
                fixed, changed = (a,b) if failed[a] == value else (b,a)
                if frame.get(fixed) == value:
                    return ident, fixed, changed
        return None

    def path(self, stream, origin, target, menu, budget, *, predictions=False):
        """Use only observed directed transitions, rechecking each first action."""
        queue = deque([(origin, [], 1., [])])
        visited = {origin}
        while queue and len(visited) <= budget:
            point, actions, confidence, expected = queue.popleft()
            if point == target:
                return (actions, confidence, expected) if predictions else (actions, confidence)
            if len(actions) >= budget:
                continue
            for action, outcomes in sorted(self.edges.get((stream, point), {}).items()):
                dest, hits = outcomes.most_common(1)[0]
                if dest in visited:
                    continue
                first = []
                support = confidence * hits / sum(outcomes.values())
                if not actions and action not in menu:
                    options = self.enables.get((stream, action), {})
                    choices = [(n/self.totals[stream, op], op) for op, n in options.items() if op in menu]
                    if not choices:
                        continue
                    probability, op = max(choices)
                    support *= probability
                    first.append(op)
                visited.add(dest)
                changes = [['available', action]] if first else []
                queue.append((dest, actions + first + [action], support,
                              expected + changes + [['position', *dest]]))
        return None

    def sighting(self, stream, role, value, origin, reset=False):
        """A new context can reopen a hypothesis. A local contradiction vetoes it."""
        boundary = self.db.execute('SELECT id FROM episode_boundaries WHERE stream=?', (stream,)).fetchone()
        since = 2**63-1 if reset else (boundary[0] if boundary else 0)
        # Keep distinct locations, so many repeats at one site cannot crowd
        # all alternatives out. SQLite associates stamp with the maximal ID.
        rows = self.db.execute("""SELECT max(o.id),json_extract(o.sensors,'$[0]') AS x,
            json_extract(o.sensors,'$[1]') AS y,o.stamp FROM episode_terms t
            JOIN episode_observations o ON o.id=t.episode
            WHERE t.value=? AND t.role=? AND o.stream=? GROUP BY x,y
            ORDER BY max(o.id) DESC LIMIT 8""", (value, role, stream))
        for ident, x, y, stamp in rows:
            if x is None or y is None or origin == (x, y):
                continue
            newer = self.db.execute("""SELECT 1 FROM episode_observations o
                JOIN episode_terms t ON t.episode=o.id
                WHERE o.stream=? AND json_extract(o.sensors,'$[0]')=? AND json_extract(o.sensors,'$[1]')=?
                AND o.id>? AND o.id>=? AND t.role=? AND t.value<>? LIMIT 1""",
                                    (stream, x, y, ident, since, role, value)).fetchone()
            if not newer:
                return ident, (x, y), stamp
        return None

    def transfer(self, stream, dest, sensory, cue=None):
        transfers = []
        # First identify the operand on *all* observed changes. A task cue
        # can agree with the operand during successful trials and be absent
        # from all incidental trials. Fitting a condition to just that subset
        # must never let the cue outrank a more explanatory source.
        active = sensory and self.senses == 'active'
        support = {}
        if active:
            for (s, action, src, d), n in self.copies.items():
                if s == stream and d == dest and len(self.examples[s,action,src,d]) >= 2:
                    support[action] = max(support.get(action, (0, False)), (n, src != cue))
        for (s, action, src, d), n in self.copies.items():
            if s != stream or d != dest or len(self.examples[s,action,src,d]) < 2:
                continue
            if active and (n, src != cue) != support[action]:
                continue
            chance = n/self.totals[s,action]
            # Preserve a reproducible operation after many failed attempts
            # only when a checked condition still predicts its effect.
            if chance <= .5 and active:
                split = self.physical.transfer(action, src, d)
                if split:
                    chance = split.likely
            if chance > .5:
                transfers.append((chance, action, src))
        return max(transfers, default=(1., None, dest))

    def predict(self, item, stamp, budget=64):
        """Propose one completion estimate and its chain of supporting evidence."""
        if not item.get('goal') or len(item.get('sensors') or []) < 2:
            return None
        self.update()
        stream, menu = item['stream'], item['actions']
        scope = json.dumps([item['goal'], 'actions'])
        frame = fields(item['symbols'])
        origin = tuple(item['sensors'][:2])
        sensory = self.senses != 'off' and stream == 'playground'
        routes = {}

        def route_to(site):
            if site not in routes:
                routes[site] = self.path(stream, origin, site, menu, budget, predictions=True)
            return routes[site]

        def consider(plan, value, operation, role, dest):
            # Keep the prerequisite in view during the trip. Otherwise each
            # step taken to test an alternative immediately triggers a return
            # to the unchanged obstruction. Coordinates change during travel.
            split = self.physical.transfer(operation, role, dest) if sensory and operation else None
            if not split or (plan['stage'] == 'recall' and split.test[1] < 2):
                return plan
            candidate = dict(plan, value=value)
            self.physical.assess(item, frame, candidate, split, operation, route_to)
            if 'sensation' not in candidate:
                return plan
            if self.senses == 'active':
                if candidate['stage'] == 'investigate':
                    candidate.pop('age', None)
                return candidate
            return dict(plan, sensation=candidate['sensation'])

        ends = self.endings(stream, scope)
        proposals = []
        for terminal in sorted({a for _, a, success, _ in ends if success}):
            examples = [(i, f) for i, a, ok, f in ends if a == terminal and ok]
            # Only varying bindings establish variables. Discovery runs can
            # also test a known value against a matched negative example.
            common = set.intersection(*(pairs(f) for _, f in examples))
            varying = {p for p in common if len({f[p[0]] for _, f in examples}) >= 2}
            contrasts = {}
            if self.discover:
                failed = [(i, f) for i, a, ok, f in ends if a == terminal and not ok]
                for pair in sorted(common - varying):
                    for _, sample in reversed(examples):
                        witness = self.contrast(pair, sample, failed, frame)
                        if witness is not None:
                            contrasts[pair] = witness
                            break
            common = sorted(varying | contrasts.keys())
            if not common:
                continue
            misses = sum(1 for _, a, ok, f in ends if a == terminal and not ok
                         and all(f.get(x) is not None and f[x] == f.get(y) for x,y in common))
            support = len(examples) + misses
            value = (len(examples) - misses) / support
            if value <= 0:
                continue
            missing, bindings = [], {}
            start = len(proposals)
            for a, b in common:
                # Infer direction from persistence, not raw frequency. A
                # transient sensory field may occur less often than its cue.
                def volatility(role):
                    return self.changes[stream, role] / max(1, self.roles[stream, role])
                if (a, b) in contrasts:
                    _, source, dest = contrasts[a, b]
                else:
                    source, dest = sorted((a, b), key=lambda r: (volatility(r), r))
                if source not in frame:
                    source, dest = dest, source
                if source not in frame:
                    break
                bindings[source] = frame[source]
                if frame[source] == frame.get(dest):
                    continue
                drift = volatility(dest)
                missing.append((drift, dest, frame[source], source))
            else:
                evidence = examples[-1][0]
                if not missing and terminal in menu:
                    proposals.append(dict(actions=[terminal], evidence=evidence, destination=origin,
                                          terminal=evidence, value=value, support=support, stage='bound',
                                          effects=[['terminal']], condition=['terminal']))
                for drift, dest, required, cue in sorted(missing):
                    probability, op, role = self.transfer(stream, dest, sensory, cue)
                    if frame.get(role) == required:
                        if op not in menu:
                            continue
                        plan = dict(actions=[op], evidence=evidence, destination=origin,
                                    terminal=evidence, value=value*probability,
                                    support=support, stage='transfer',
                                    effects=[['field', dest, required]],
                                    condition=['field', dest, required])
                        proposals.append(consider(plan, value, op, role, dest))
                        break
                    found = self.sighting(stream, role, required, origin, item.get('reset_context'))
                    if not found:
                        continue
                    ident, pos, at = found
                    path = route_to(pos)
                    if path:
                        actions, reliability, effects = path
                        plan = dict(actions=actions, evidence=ident, destination=pos,
                                    age=round(stamp-at, 4), terminal=evidence,
                                    value=value*probability*reliability,
                                    effects=effects, condition=['position', *pos],
                                    prerequisite=['field', role, required],
                                    support=support, stage='recall')
                        proposals.append(consider(plan, value*reliability, op, role, dest))
                        break
            for proposal in proposals[start:]:
                # Describe the discovered role bindings, including ones which
                # already hold. No task or object names enter the planner.
                proposal.update(bindings=bindings, relations=common, final_action=terminal)
            if contrasts:
                for proposal in proposals[start:]:
                    proposal['contrast'] = [i for i, _, _ in contrasts.values()]
        return max(proposals, key=lambda p: p['value'], default=None)


def apply_forecast(proposal, completions):
    """Blend evidence into the existing forecast before its normal use by the chooser."""
    action = proposal['actions'][0]
    if action not in completions:
        return
    forecast = completions[action]
    support = proposal['support']
    prior = forecast['value']
    estimate = (prior + proposal['value'] * support) / (1 + support)
    proposal.update(prior=prior, estimate=estimate)
    if not proposal.get('masked'):
        forecast.update(value=estimate, support=forecast['support'] + support)
