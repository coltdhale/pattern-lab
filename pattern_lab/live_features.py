"""Common firings, relative bindings and online models of sensor changes."""
from dataclasses import dataclass
from collections import Counter, defaultdict
from hashlib import sha256
import json
import math

from .live_credit import credit
from .live_arithmetic import LiveArithmetic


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
    # A position-independent description competes alongside ordered windows.
    # No count is given a preferred outcome or action.
    counts = Counter(values)
    if len(counts) > 1:
        for token, count in counts.items():
            yield Firing(f'roles/count/{count}', channel, (token,))
    for start in range(len(values) - 1):
        slots = {}
        roles = []
        for token in values[start:start + width]:
            roles.append(slots.setdefault(token, len(slots)))
            if len(roles) >= 2:
                signature = ''.join(map(str, roles))
                yield Firing('roles/' + signature, channel, tuple(slots))


def observations(item, activations, occurrences):
    for signal in item.get('timing', {}).get('signals', ()):
        yield Firing(signal, 'time')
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
        if occurrence['channel'] == 'sensor':
            index = occurrence['region'][0]
            name = occurrence['model_id']
            yield Firing(f'sensor/{index}/{name}', 'sensor', (name,))
        elif occurrence['channel'] == 'vision':
            x, y = occurrence['region']
            name = occurrence['model_id']
            rows[y].append((x, name))
            yield Firing(f'at/{x}/{y}/{name}', 'vision', (name,))
    for row in rows.values():
        yield from bindings([name for _, name in sorted(row)], 'vision')


class Attention:
    def __init__(self, db, resources=None):
        self.db = db
        self.arithmetic = LiveArithmetic(db, resources=resources)
        db.executescript("""
            CREATE TABLE IF NOT EXISTS live_attention (
                node TEXT PRIMARY KEY, uses INTEGER, relevance REAL, progress REAL);
            CREATE TABLE IF NOT EXISTS live_attention_feedback (
                node TEXT PRIMARY KEY, gain REAL, progress REAL, weight REAL, tick INTEGER);
            CREATE TABLE IF NOT EXISTS live_attention_outcomes (
                node TEXT PRIMARY KEY, gain REAL, weight REAL, tick INTEGER);
        """)

    def forecast(self, action, sensors, budget, capacity=None):
        return self.arithmetic.forecast(action, sensors, budget, capacity)

    def transforms(self, prior, current):
        firings = []
        for channel, op, left, right, residual in self.arithmetic.resolve(prior, current):
            sign = (residual > 0) - (residual < 0)
            if isinstance(left, int) and isinstance(right, int):
                name = f'transform/{op}/{left}/{right}/{channel}/{sign}'
            else:
                name = f'expression/{identity((op, left, right))}/{channel}/{sign}'
            firings.append(Firing(name, 'sensor', (left, right), residual))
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
            for node, gain, progress, weight in self.db.execute(
                    f'SELECT node,gain,progress,weight FROM live_attention_feedback WHERE node IN ({marks})', keys):
                evidence[node] = evidence.get(node, 1.) + (gain + max(0., progress)) / (1 + weight)
            for node, gain, weight in self.db.execute(
                    f'SELECT node,gain,weight FROM live_attention_outcomes WHERE node IN ({marks})', keys):
                evidence[node] = evidence.get(node, 1.) + gain / (1 + weight)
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

    def feedback(self, node, gain, progress, tick):
        credit(self.db, 'live_attention_feedback', dict(node=node),
               dict(gain=gain, progress=progress, weight=1), tick, decay=.9)

    def credit(self, node, gain, progress):
        self.db.execute("""INSERT INTO live_attention VALUES (?,1,?,?)
            ON CONFLICT(node) DO UPDATE SET relevance=.9*relevance+.1*excluded.relevance,
            progress=.9*progress+.1*excluded.progress""", (node, gain, progress))
