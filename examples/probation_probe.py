"""Mechanism trial with stationary and reversed three-bit outcomes."""
import itertools
import json
import random
from copy import deepcopy
from pattern_lab.probation import Probation


def run(seed):
    rng = random.Random(seed)
    model = Probation()
    cases = list(itertools.product((0, 1), repeat=3))
    def frame(bits):
        return [f'{i}:{x}' for i,x in enumerate(bits)]
    for _ in range(80):
        rng.shuffle(cases)
        for bits in cases:
            model.learn(frame(bits), sum(bits) % 2)
    original = deepcopy(model)
    frozen = deepcopy(model)
    def accuracy(learner, invert=0, disabled=()):
        return sum((learner.predict(frame(bits), disabled) >= .5) == bool(sum(bits)%2 ^ invert)
                   for bits in cases)
    before = accuracy(model)
    masked = accuracy(model, disabled=set(model.records))
    for _ in range(200):
        rng.shuffle(cases)
        for bits in cases:
            model.learn(frame(bits), sum(bits)%2 ^ 1)
    return dict(seed=seed, before=before, masked=masked, after_reversal=accuracy(model,1),
                frozen_reversal=accuracy(frozen,1), original_retained=accuracy(original),
                active=sum(r['active'] for r in model.records.values()), records=len(model.records))


if __name__ == '__main__':
    print(json.dumps([run(s) for s in range(20)], indent=2))
