"""Experimental bounded recurring pairs and independently scored children."""
from collections import Counter, deque
from itertools import combinations
import math


class Composition:
    def __init__(self, parent_limit=32, child_limit=128, minimum=24, gain=3):
        self.parent_limit, self.child_limit = parent_limit, child_limit
        self.minimum, self.gain = minimum, gain
        self.parents = {}
        self.children = {}
        self.history = deque(maxlen=32)
        self.baseline = Counter()
        self.step = 0

    def active(self, symbols, disabled=()):
        present = set(symbols)
        blocked = set(disabled)
        return {name for name, pair in self.parents.items()
                if name not in blocked and set(pair) <= present}

    def predict(self, symbols, disabled=()):
        active = self.active(symbols, disabled)
        present = set(symbols)
        possible = [(sum(rec['counts'].values()), key, rec)
                    for key, rec in self.children.items()
                    if rec['active'] and key[0] in active and key[1] in present]
        counts = max(possible, default=(0, (), {'counts': self.baseline}))[2]['counts']
        return (counts[1] + 1) / (sum(counts.values()) + 2)

    def learn(self, symbols, outcome):
        if outcome not in (0, 1):
            raise ValueError('outcome must be binary')
        symbols = set(symbols)
        if len(symbols) > 32 or any(not isinstance(item, str) for item in symbols):
            raise ValueError('expected at most 32 string symbols')
        self.step += 1
        active = self.active(symbols)
        base = (self.baseline[1]+1)/(sum(self.baseline.values())+2)
        for (parent, third), record in list(self.children.items()):
            if parent in active and third in symbols:
                counts = record['counts']
                p = (counts[1]+1)/(sum(counts.values())+2)
                record['gain'] += math.log2((p if outcome else 1-p)/(base if outcome else 1-base))
                counts[outcome] += 1
                record['last'] = self.step
                if sum(counts.values()) >= self.minimum and record['gain'] >= self.gain:
                    record['active'] = True
            if self.step - record['last'] >= 512:
                del self.children[parent, third]
        # The fixed parent pool is probationary. Parents become useful only through children.
        for parent in sorted(active):
            for third in sorted(symbols - set(self.parents[parent])):
                key = parent, third
                if key not in self.children and len(self.children) < self.child_limit:
                    self.children[key] = {'counts': Counter(), 'gain': 0., 'active': False, 'last': self.step}
        pairs = set(combinations(sorted(symbols), 2))
        # Occurrences in any earlier frame establish recurrence.
        recurring = pairs & set().union(*self.history) if self.history else set()
        self.history.append(pairs)
        known = set(self.parents.values())
        for pair in sorted(recurring - known):
            if len(self.parents) >= self.parent_limit:
                break
            self.parents[f'P{len(self.parents)+1}'] = pair
        self.baseline[outcome] += 1
