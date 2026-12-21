"""Parent-child probes, including frozen copies and a held-out distractor."""
import itertools
import json
import random
from copy import deepcopy
from pattern_lab.composition import Composition


def run(seed):
    rng = random.Random(seed)
    learner = Composition()
    cases = list(itertools.product((0, 1), repeat=3))
    def symbols(bits, context):
        return [f'v{i}:{bit}' for i,bit in enumerate(bits)] + [context]
    for _ in range(80):
        rng.shuffle(cases)
        for bits in cases:
            learner.learn(symbols(bits, 'train'), sum(bits)%2)
    frozen = deepcopy(learner)
    def score(model, context, inverse=False, disabled=()):
        return sum((model.predict(symbols(bits, context), disabled)>=.5) == bool(sum(bits)%2 ^ inverse) for bits in cases)
    before = score(learner, 'new')
    masked = score(learner, 'new', disabled=set(learner.parents))
    for _ in range(200):
        rng.shuffle(cases)
        for bits in cases:
            learner.learn(symbols(bits, 'train'), sum(bits)%2 ^ 1)
    return dict(seed=seed, heldout=before, masked=masked, adapted=score(learner,'new',True),
                frozen=score(frozen,'new',True), parents=len(learner.parents),
                active_children=sum(r['active'] for r in learner.children.values()),
                sample=next(({'parent': p, 'parts': learner.parents[p], 'third': third}
                             for (p, third), rec in learner.children.items() if rec['active']), None))


if __name__ == '__main__':
    print(json.dumps([run(seed) for seed in range(20)], indent=2))
