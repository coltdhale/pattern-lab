"""Fixed two-target recognition benchmark, with a cue before the image.

The evaluator supplies binary feedback labels during training. Evaluation is
frozen and the hidden target is never supplied as a model feature.
"""
from collections import Counter
import random

from pattern_lab.development import DevelopmentLab
from pattern_lab.hierarchy import Hierarchy, probability

MARKS = (
    [1, 0, 0, 1, 0, 0, 1, 1, 1],
    [0, 1, 0, 1, 1, 1, 0, 1, 0],
)


def episodes(rng, count, cues):
    conditions = [(target, side) for target in range(2) for side in range(2)] * (count // 4)
    rng.shuffle(conditions)
    for target, side in conditions:
        left = target if side == 0 else 1 - target
        yield cues[target], MARKS[left], MARKS[1-left], side


def features(lab, cue, left, right, learn):
    # The cue was observed on the preceding tick in this benchmark.
    cue_id = lab.encode('text', [(cue >> bit) & 1 for bit in range(8)], learn)
    left_id = lab.encode('vision', left, learn)
    right_id = lab.encode('vision', right, learn)
    return [f'cue:{cue_id}', f'left:{left_id}', f'right:{right_id}']


def run(seed):
    rng = random.Random(seed)
    cues = rng.sample(range(97, 123), 2)
    lab = DevelopmentLab()
    graph = Hierarchy(minimum=12, gain=2, limit=64, seed=seed)
    base = Counter()
    marginal = {}
    for cue, left, right, target in episodes(rng, 400, cues):
        ids = features(lab, cue, left, right, True)
        graph.learn(ids, target)
        base[target] += 1
        for name in ids:
            marginal.setdefault(name, Counter())[target] += 1
    scores = Counter()
    for cue, left, right, target in episodes(rng, 100, cues):
        ids = features(lab, cue, left, right, False)
        p, _, _ = graph.predict(ids)
        ablated, _, _ = graph.predict(ids, disabled=frozenset(graph.definitions))
        independent = sum(probability(marginal.get(name, Counter())) for name in ids) / len(ids)
        shuffled = features(lab, rng.choice(cues), left, right, False)
        control, _, _ = graph.predict(shuffled)
        for name, prediction in [('graph', p), ('frequency', probability(base)),
                                 ('marginal', independent), ('ablated', ablated),
                                 ('shuffled', control)]:
            scores[name] += int(int(prediction >= .5) == target)
    return dict(scores), len(graph.definitions)


if __name__ == '__main__':
    for seed in range(5):
        result, models = run(seed)
        print(f'seed={seed} accuracy={result} learned_models={models}')
