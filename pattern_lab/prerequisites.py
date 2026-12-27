"""Ground a terminal role relation in earlier, directed, observed changes.

This learner has no simulator imports. Its two spatial channels are the same
ones used for episodic search. All action names, fields and bindings are data.
"""
from collections import Counter, defaultdict, deque
from itertools import combinations
import json

from .episodic import EpisodicMemory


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

    def __init__(self, db):
        self.db = db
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
            self.ends[stream, scope].append((ident, action, success, fields(json.loads(raw))))
        for row in self.db.execute('''
                SELECT t.rowid,a.stream,t.action,a.symbols,b.symbols,a.sensors,b.sensors,
                       ma.actions,mb.actions FROM episode_transitions t
                JOIN episode_observations a ON a.id=t.source
                JOIN episode_observations b ON b.id=t.target AND a.stream=b.stream
                LEFT JOIN episode_menus ma ON ma.id=a.id LEFT JOIN episode_menus mb ON mb.id=b.id
                WHERE t.rowid>? ORDER BY t.rowid''', (self.cursor,)):
            self.cursor, stream, action, a, b, x, y, old_menu, new_menu = row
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
            origin, target = tuple((json.loads(x) or [])[:2]), tuple((json.loads(y) or [])[:2])
            if len(origin) == len(target) == 2:
                self.edges[stream, origin][action][target] += 1
                if origin == target and old_menu and new_menu:
                    for enabled in set(json.loads(new_menu)) - set(json.loads(old_menu)):
                        self.enables[stream, enabled][action] += 1

    def path(self, stream, origin, target, menu, budget):
        """Use only observed directed transitions, rechecking each first action."""
        queue = deque([(origin, [], 1.)])
        visited = {origin}
        while queue and len(visited) <= budget:
            point, actions, confidence = queue.popleft()
            if point == target:
                return actions, confidence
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
                queue.append((dest, actions + first + [action], support))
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

    def predict(self, item, stamp, budget=64):
        """Propose one completion estimate and its chain of supporting evidence."""
        if not item.get('goal') or len(item.get('sensors') or []) < 2:
            return None
        self.update()
        stream, menu = item['stream'], item['actions']
        scope = json.dumps([item['goal'], 'actions'])
        frame = fields(item['symbols'])
        origin = tuple(item['sensors'][:2])
        ends = self.ends.get((stream, scope), [])[-256:]
        proposals = []
        for terminal in sorted({a for _, a, success, _ in ends if success}):
            examples = [(i, f) for i, a, ok, f in ends if a == terminal and ok]
            # A name appearing once cannot establish a variable. Keep only
            # equalities shared by successes across different bound values.
            common = set.intersection(*(pairs(f) for _, f in examples))
            common = sorted((a,b) for a,b in common if len({f[a] for _, f in examples}) >= 2)
            if not common:
                continue
            misses = sum(1 for _, a, ok, f in ends if a == terminal and not ok
                         and all(f.get(x) is not None and f[x] == f.get(y) for x,y in common))
            support = len(examples) + misses
            value = (len(examples) - misses) / support
            if value <= 0:
                continue
            missing = []
            for a, b in common:
                if a in frame and frame[a] == frame.get(b):
                    continue
                # Infer direction from persistence, not raw frequency. A
                # transient sensory field may occur less often than its cue.
                def volatility(role):
                    return self.changes[stream, role] / max(1, self.roles[stream, role])
                source, dest = sorted((a, b), key=lambda r: (volatility(r), r))
                if source not in frame:
                    source, dest = dest, source
                if source not in frame:
                    break
                drift = volatility(dest)
                missing.append((drift, dest, frame[source]))
            else:
                evidence = examples[-1][0]
                if not missing and terminal in menu:
                    proposals.append(dict(actions=[terminal], evidence=evidence, destination=origin,
                                          terminal=evidence, value=value, support=support, stage='bound'))
                for drift, dest, required in sorted(missing):
                    transfers = [(n/self.totals[s,a], a, src) for (s,a,src,d),n in self.copies.items()
                                 if s == stream and d == dest and len(self.examples[s,a,src,d]) >= 2
                                 and 2*n > self.totals[s,a]]
                    # A mere coincidence on a small minority of moves is
                    # insufficient evidence that the action copies a value.
                    probability, op, role = max(transfers, default=(1., None, dest))
                    if frame.get(role) == required:
                        if op not in menu:
                            continue
                        proposals.append(dict(actions=[op], evidence=evidence, destination=origin,
                                              terminal=evidence, value=value*probability,
                                              support=support, stage='transfer'))
                        break
                    found = self.sighting(stream, role, required, origin, item.get('reset_context'))
                    if not found:
                        continue
                    ident, pos, at = found
                    path = self.path(stream, origin, pos, menu, budget)
                    if path:
                        actions, reliability = path
                        proposals.append(dict(actions=actions, evidence=ident, destination=pos,
                                              age=round(stamp-at, 4), terminal=evidence,
                                              value=value*probability*reliability,
                                              support=support, stage='recall'))
                        break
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
