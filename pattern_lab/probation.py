"""Bounded shadow trials for recurring three-part conjunctions."""
from collections import Counter, deque
from itertools import combinations
import math


class Probation:
    def __init__(self, limit=128, minimum=32, gain=4):
        self.limit, self.minimum, self.gain = limit, minimum, gain
        self.records = {}
        self.recent = deque(maxlen=16)
        self.baseline = Counter()
        self.step = 0

    def predict(self, symbols, disabled=()):
        present = set(symbols)
        candidates = [(sum(record['counts'].values()), key, record) for key, record in self.records.items()
                      if record['active'] and set(key) <= present and key not in disabled]
        counts = max(candidates, default=(0, (), {'counts': self.baseline}))[2]['counts']
        return (counts[1]+1)/(sum(counts.values())+2)

    def learn(self, symbols, outcome):
        self.step += 1
        active = set(symbols)
        base = (self.baseline[1]+1)/(sum(self.baseline.values())+2)
        for key, rec in list(self.records.items()):
            if set(key) <= active:
                counts = rec['counts']
                p = (counts[1]+1)/(sum(counts.values())+2)
                rec['gain'] += math.log2((p if outcome else 1-p)/(base if outcome else 1-base))
                counts[outcome] += 1
                rec['last'] = self.step
                if not rec['active'] and sum(counts.values()) >= self.minimum and rec['gain'] >= self.gain:
                    rec['active'] = True
            if self.step-rec['last'] > 512:
                del self.records[key]
        # A triple enters probation only after all of its pairs recur in recent frames.
        pairs = set(combinations(sorted(active), 2))
        recurring = pairs & set().union(*self.recent) if self.recent else set()
        self.recent.append(pairs)
        for triple in combinations(sorted(active), 3):
            if all(pair in recurring for pair in combinations(triple, 2)):
                if triple not in self.records and len(self.records) < self.limit:
                    self.records[triple] = dict(counts=Counter(), gain=0., active=False, last=self.step)
        self.baseline[outcome] += 1
