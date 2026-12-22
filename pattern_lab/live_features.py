"""Common firings, relative bindings and online models of sensor changes."""
from dataclasses import dataclass
from collections import defaultdict
from hashlib import sha256
import json
import math

from .relations import Value, apply


def identity(value):
    """Stable compact key for an observed state or a user-supplied label."""
    data = json.dumps(value, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
    return sha256(data.encode()).hexdigest()


@dataclass(frozen=True)
class Firing:
    name: str
    channel: str
    inputs: tuple = ()
    value: float | None = None


def bindings(values, channel, width=4):
    """Bind the same variable to equal inputs, irrespective of literal identity."""
    for start in range(len(values) - 1):
        slots = {}
        roles = []
        for token in values[start:start + width]:
            roles.append(slots.setdefault(token, len(slots)))
            if len(roles) >= 2:
                signature = ''.join(map(str, roles))
                yield Firing('roles/' + signature, channel, tuple(slots))


def observations(item, activations, occurrences):
    if item.get('goal'):
        yield Firing('goal/' + item['goal'], 'goal')
    for name in activations:
        yield Firing('sense/' + name, name.partition(':')[0])
    symbols = item.get('symbols') or []
    for symbol in symbols:
        yield Firing('symbol/' + symbol, 'symbols')
    yield from bindings(symbols, 'symbols')
    if item.get('text'):
        words = item['text'].split()
        yield from bindings(words, 'text')
        for word in words:
            yield Firing('word/' + word, 'text')
    # Preserve position and multiplicity even when one detector fires many times.
    rows = defaultdict(list)
    for occurrence in occurrences:
        if occurrence['channel'] == 'vision':
            x, y = occurrence['region']
            name = occurrence['model_id']
            rows[y].append((x, name))
            yield Firing(f'at/{x}/{y}/{name}', 'vision', (name,))
    for row in rows.values():
        yield from bindings([name for _, name in sorted(row)], 'vision')


class Attention:
    def __init__(self, db):
        self.db = db
        self.operations = ('add', 'subtract', 'multiply', 'divide')
        db.executescript("""
            CREATE TABLE IF NOT EXISTS live_attention (
                node TEXT PRIMARY KEY, uses INTEGER, relevance REAL, progress REAL);
            CREATE TABLE IF NOT EXISTS live_transforms (
                action TEXT, width INTEGER, channel INTEGER, op TEXT, lhs INTEGER, rhs INTEGER,
                gain REAL, trials INTEGER, PRIMARY KEY(action,width,channel,op,lhs,rhs));
            CREATE INDEX IF NOT EXISTS live_transform_rank ON live_transforms(
                action,width,channel,gain DESC);
            CREATE TABLE IF NOT EXISTS transform_search (
                action TEXT, width INTEGER, cursor INTEGER, PRIMARY KEY(action,width));
        """)

    def forecast(self, action, sensors, budget):
        """Reuse leading rules and rotate through new operand bindings on each visit."""
        size = len(sensors)
        if not size:
            return []
        numbers = [Value('scalar', '', '', value) for value in sensors]
        row = self.db.execute('SELECT cursor FROM transform_search WHERE action=? AND width=?',
                              (action, size)).fetchone()
        start = row[0] if row else 0
        trials = min(size**2, max(1, budget // size))
        predictions = []
        for channel in range(size):
            candidates = {}
            leaders = self.db.execute("""SELECT op,lhs,rhs,gain FROM live_transforms
                WHERE action=? AND width=? AND channel=? AND gain>0
                ORDER BY gain DESC LIMIT ?""", (action, size, channel, len(self.operations)))
            for op, left, right, gain in leaders:
                candidates[op, left, right] = gain
            for offset in range(trials):
                left, right = divmod((start + offset) % (size**2), size)
                for op in self.operations:
                    candidates.setdefault((op, left, right), 0.)
            for (op, left, right), gain in candidates.items():
                value = apply(op, numbers[left], numbers[right])
                if value.reason is None and 0 <= value.data <= 1:
                    predictions.append((channel, op, left, right, value.data, gain))
        self.db.execute("""INSERT OR REPLACE INTO transform_search VALUES (?,?,?)""",
                        (action, size, (start+trials) % (size**2)))
        return predictions

    def transforms(self, prior, current):
        previous = prior['sensors']
        if len(previous) != len(current):
            return []
        firings = []
        for channel, op, left, right, forecast, advantage in prior.get('transforms', ()):
            actual = current[channel]
            gain = abs(previous[channel] - actual) - abs(forecast - actual)
            if advantage > 0:
                residual = actual - forecast
                sign = (residual > 0) - (residual < 0)
                name = f'transform/{op}/{left}/{right}/{channel}/{sign}'
                firings.append(Firing(name, 'sensor', (left, right), residual))
            self.db.execute("""INSERT INTO live_transforms VALUES (?,?,?,?,?,?,?,1)
                ON CONFLICT(action,width,channel,op,lhs,rhs) DO UPDATE SET
                gain=.95*gain+excluded.gain, trials=trials+1""",
                            (prior['action'], len(current), channel, op, left, right, gain))
        return firings

    def select(self, firings, limit):
        # One representative per active channel, then compete for spare capacity.
        unique = {}
        for firing in firings:
            unique.setdefault(firing.name, firing)
        evidence = {}
        names = list(unique)
        for start in range(0, len(names), 256):
            keys = names[start:start + 256]
            marks = ','.join('?' for _ in keys)
            for node, uses, relevance, progress in self.db.execute(
                    f'SELECT node,uses,relevance,progress FROM live_attention WHERE node IN ({marks})', keys):
                evidence[node] = relevance + max(0., progress) + 1 / math.sqrt(1 + uses)
        ranked = sorted(unique.values(), key=lambda f: evidence.get(f.name, 1.), reverse=True)
        leaders = {}
        for firing in ranked:
            leaders.setdefault(firing.channel, firing)
        selected = list(leaders.values())[:limit]
        seen = {f.name for f in selected}
        for firing in ranked:
            if len(selected) >= limit:
                break
            if firing.name not in seen:
                selected.append(firing)
        self.db.executemany("""INSERT INTO live_attention VALUES (?,1,0,0)
            ON CONFLICT(node) DO UPDATE SET uses=uses+1""", ((f.name,) for f in selected))
        return selected, unique

    def credit(self, node, gain, progress):
        self.db.execute("""INSERT INTO live_attention VALUES (?,1,?,?)
            ON CONFLICT(node) DO UPDATE SET relevance=.9*relevance+.1*excluded.relevance,
            progress=.9*progress+.1*excluded.progress""", (node, gain, progress))
