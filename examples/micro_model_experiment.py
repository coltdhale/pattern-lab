"""Compare frozen hidden activations with raw patches on noisy recognition.

Only reconstruction examples enter the neural learner. Class names are used by
the evaluator to construct reference vectors and measure recognition later.
"""
import random
from statistics import mean

from pattern_lab.micro_models import PatchAutoencoder


PATCHES = (
    (0, 0, 0, 1, 1, 1, 0, 0, 0),
    (0, 1, 0, 0, 1, 0, 0, 1, 0),
    (1, 0, 0, 1, 0, 0, 1, 1, 1),
    (0, 0, 1, 0, 0, 1, 1, 1, 1),
    (1, 0, 0, 0, 1, 0, 0, 0, 1),
    (0, 0, 1, 0, 1, 0, 1, 0, 0),
)


def noisy(patch, rng, rate):
    return tuple(1 - value if rng.random() < rate else value for value in patch)


def nearest(values, references):
    return min(range(len(references)), key=lambda i: sum(
        (a - b) ** 2 for a, b in zip(values, references[i])))


def run(seed):
    rng = random.Random(seed)
    training = [noisy(rng.choice(PATCHES), rng, .05) for _ in range(6000)]
    heldout = [(i, noisy(patch, rng, .12)) for i, patch in enumerate(PATCHES)
               for _ in range(100)]
    model = PatchAutoencoder(seed, learning_rate=.6)
    initial = mean(model.loss(patch) for _, patch in heldout)
    for patch in training:
        model.observe(patch)
    final = mean(model.loss(patch) for _, patch in heldout)
    references = [model.encode(patch) for patch in PATCHES]
    neural = sum(nearest(model.encode(patch), references) == expected
                 for expected, patch in heldout)
    raw = sum(nearest(patch, PATCHES) == expected for expected, patch in heldout)
    return {'heldout': len(heldout), 'loss_initial': round(initial, 4),
            'loss_final': round(final, 4), 'raw_correct': raw,
            'neural_correct': neural}


if __name__ == '__main__':
    for seed in range(5):
        print(f'seed={seed} {run(seed)}')
