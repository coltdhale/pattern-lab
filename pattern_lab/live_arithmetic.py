"""Bounded online search over binary expression trees on normalized sensors.

Integers refer to raw channels. Tuples are immutable (operator, left, right)
trees. A retained tree is self-contained even when its parents are evicted.
"""
import json
from functools import lru_cache

from .relations import Value, apply


def freeze(data):
    if isinstance(data, int):
        return data
    op, left, right = data
    return op, freeze(left), freeze(right)


def expression(op, left, right):
    if op in ('add', 'multiply') and repr(left) > repr(right):
        left, right = right, left
    return op, left, right


def complexity(tree):
    if isinstance(tree, int):
        return 0
    return 1 + complexity(tree[1]) + complexity(tree[2])


class LiveArithmetic:
    operations = ('add', 'subtract', 'multiply', 'divide')

    def __init__(self, db, capacity=32, resources=None):
        self.db = db
        self.capacity = capacity
        self.resources = resources
        db.executescript("""
            CREATE TABLE IF NOT EXISTS live_transforms (
                action TEXT, width INTEGER, channel INTEGER, op TEXT, lhs INTEGER, rhs INTEGER,
                gain REAL, trials INTEGER, PRIMARY KEY(action,width,channel,op,lhs,rhs));
            CREATE INDEX IF NOT EXISTS live_transform_rank ON live_transforms(
                action,width,channel,gain DESC);
            CREATE TABLE IF NOT EXISTS transform_search (
                action TEXT, width INTEGER, cursor INTEGER, PRIMARY KEY(action,width));
            CREATE TABLE IF NOT EXISTS live_compositions (
                action TEXT, width INTEGER, channel INTEGER, tree TEXT, cost INTEGER,
                gain REAL, trials INTEGER, PRIMARY KEY(action,width,channel,tree));
        """)

    def leaders(self, key, budget, capacity):
        candidates = {}
        for op, a, b, gain in self.db.execute("""SELECT op,lhs,rhs,gain FROM live_transforms
                WHERE action=? AND width=? AND channel=? AND gain>0
                ORDER BY gain DESC,op,lhs,rhs LIMIT ?""", (*key, len(self.operations))):
            candidates.setdefault(expression(op, a, b), gain)
        for tree, gain in self.db.execute("""SELECT tree,gain FROM live_compositions
                WHERE action=? AND width=? AND channel=? AND gain>0 AND cost<=?
                ORDER BY gain/cost DESC,tree LIMIT ?""", (*key, budget, max(1, capacity // 8))):
            candidates[freeze(json.loads(tree))] = gain
        return candidates

    def proposals(self, width, cursor, budget, parents):
        trials = min(width**2, max(1, budget // width))
        for offset in range(trials):
            i = cursor + offset
            a, b = divmod(i % (width**2), width)
            for op in self.operations:
                yield expression(op, a, b)

        # Rotate through unproven intermediate operations as well. An internal
        # product or quotient need not itself predict any next sensor.
        count = max(1, budget // width)
        for offset in range(count):
            i = cursor + offset
            j, raw = divmod(i, width)
            p, operation = divmod(j, len(self.operations))
            a, b = divmod(p % (width**2), width)
            probe = expression(self.operations[operation], a, b)
            pairs = [(probe, raw)]
            if parents:
                parent = parents[j % len(parents)]
                pairs.append((parent, raw))
                pairs.append((parents[i % len(parents)], parents[(i // len(parents)) % len(parents)]))
            for left, right in pairs:
                if 1 + complexity(left) + complexity(right) > budget:
                    continue
                for op in self.operations:
                    yield expression(op, left, right)
                    if op in ('subtract', 'divide'):
                        yield expression(op, right, left)

    def forecast(self, action, sensors, budget, capacity=None):
        width = len(sensors)
        if not width:
            return []
        row = self.db.execute('SELECT cursor FROM transform_search WHERE action=? AND width=?',
                              (action, width)).fetchone()
        cursor = row[0] if row else 0
        leaders = [self.leaders((action, width, channel), budget, capacity or self.capacity)
                   for channel in range(width)]
        # A useful model of one channel may explain another channel too.
        parents = list(dict.fromkeys(tree for group in leaders for tree in group))
        proposals = dict.fromkeys(self.proposals(width, cursor, budget, parents), 0.)

        @lru_cache(maxsize=None)
        def evaluate(tree):
            if isinstance(tree, int):
                return Value('scalar', '', '', sensors[tree])
            op, left, right = tree
            return apply(op, evaluate(left), evaluate(right))

        predictions = []
        for channel, retained in enumerate(leaders):
            for tree, gain in (proposals | retained).items():
                value = evaluate(tree)
                if value.reason is None:
                    predictions.append((channel, *tree, value.data, gain))
        evaluate.cache_clear()
        self.db.execute('INSERT OR REPLACE INTO transform_search VALUES (?,?,?)',
                        (action, width, cursor + max(1, budget // width)))
        return predictions

    def resolve(self, prior, current):
        """Score precisely the trees issued before the new sample was seen."""
        previous = prior['sensors']
        if len(previous) != len(current):
            return []
        raw, compound, signals = [], [], []
        capacity = prior.get('resources', {}).get('retention', self.capacity)
        gains = {}
        work = 0
        for channel, op, left, right, forecast, advantage in prior.get('transforms', ()):
            key = prior['action'], len(current), channel
            actual = current[channel]
            residual = actual - forecast
            # A normalized target has maximum baseline loss one. Penalize
            # out-of-range forecasts without overflowing on a large quotient.
            loss = abs(residual) if 0 <= forecast <= 1 else 1.
            gain = abs(previous[channel] - actual) - loss
            cost = complexity((op, left, right))
            work += cost
            # Judge only the winner selected by past evidence. Picking the
            # smallest residual after observing the answer would reward noise.
            if advantage > 0:
                key_score = channel, cost > 1
                score = advantage / cost
                if key_score not in gains or score > gains[key_score][0]:
                    gains[key_score] = (score, gain)
            if advantage > 0 and 0 <= forecast <= 1:
                signals.append((channel, op, left, right, residual))
            if isinstance(left, int) and isinstance(right, int):
                raw.append((*key, op, left, right, gain))
            else:
                tree = (op, left, right)
                compound.append((*key, json.dumps(tree, separators=(',', ':')), cost, gain))
        self.db.executemany("""INSERT INTO live_transforms VALUES (?,?,?,?,?,?,?,1)
            ON CONFLICT(action,width,channel,op,lhs,rhs) DO UPDATE SET
            gain=.95*gain+excluded.gain, trials=trials+1""", raw)
        self.db.executemany("""INSERT INTO live_compositions VALUES (?,?,?,?,?,?,1)
            ON CONFLICT(action,width,channel,tree) DO UPDATE SET
            gain=.95*gain+excluded.gain, trials=trials+1""", compound)
        for key in {row[:3] for row in compound}:
            self.db.execute("""DELETE FROM live_compositions WHERE rowid IN (
                SELECT rowid FROM live_compositions WHERE action=? AND width=? AND channel=?
                ORDER BY gain/cost DESC,trials DESC,cost,tree LIMIT -1 OFFSET ?)""",
                            (*key, capacity))
        if self.resources and work and prior.get('decision'):
            width = len(current)
            tick = prior['decision']['tick']
            scope = prior['memory']['scope']
            # A simple model's miss cannot earn credit for a nested forecast
            # which was never issued. With no simple model use persistence.
            extra = sum(gains[i, True][1] - gains.get((i, False), (0., 0.))[1]
                        for i in range(width) if (i, True) in gains) / width
            # Select between simple and nested models by pre-observation
            # advantage. Never choose the better of two realized errors.
            issued = sum(max((gains.get((i, kind), (0., 0.)) for kind in (False, True)),
                             key=lambda entry: entry[0])[1] for i in range(width)) / width
            retained = self.db.execute("""SELECT count(*) FROM live_compositions
                WHERE action=? AND width=?""", (prior['action'], width)).fetchone()[0]
            self.resources.record(scope, 'arithmetic', issued, work / 256, tick)
            self.resources.record(scope, 'retention', extra, retained / 32, tick)
        return signals
