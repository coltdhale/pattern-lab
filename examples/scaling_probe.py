"""Measure higher-order parity learning against pair and full-context tables."""
import itertools
import json
import random
import time
from collections import Counter, defaultdict
from pattern_lab.hierarchy import Hierarchy
from pattern_lab.reward_transfer import PairRewards


def trial(seed, size, epochs=600):
    rng = random.Random(seed)
    hierarchy = Hierarchy(minimum=12, limit=512, proposal_budget=128, seed=seed)
    pair = PairRewards()
    table = defaultdict(Counter)
    assignments = list(itertools.product((0, 1), repeat=size))
    start = time.monotonic()
    for _ in range(epochs):
        rng.shuffle(assignments)
        for bits in assignments:
            signals = [f'bit:{i}:{bit}' for i, bit in enumerate(bits)]
            label = sum(bits) % 2
            hierarchy.learn(signals, label)
            pair.learn(signals, label)
            table[bits][label] += 1
    scores = Counter()
    for bits in assignments:
        signals = [f'bit:{i}:{bit}' for i, bit in enumerate(bits)]
        target = sum(bits) % 2
        p, model, _ = hierarchy.predict(signals)
        scores['hierarchy'] += (p >= .5) == bool(target)
        scores['pair'] += (pair.predict(signals) >= .5) == bool(target)
        scores['full_table'] += (table[bits][1] >= table[bits][0]) == bool(target)
    return dict(seed=seed, variables=size, total=len(assignments), correct=dict(scores),
                active=len(hierarchy.definitions), candidates=len(hierarchy.candidates),
                table_entries=len(table), seconds=round(time.monotonic()-start,3))


if __name__ == '__main__':
    print(json.dumps([trial(seed,n) for n in (2,3,4) for seed in range(5)],indent=2))
