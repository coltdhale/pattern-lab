"""Frozen evaluation of prediction, graph growth and adaptation under pressure."""
import math
import random
from statistics import mean

from pattern_lab.hierarchy import Hierarchy


def loss(probability, outcome):
    return -math.log2(probability if outcome else 1 - probability)


def evaluate(model, samples):
    disabled = set(model.definitions)
    losses, baseline = [], []
    nested = 0
    for symbols, outcome in samples:
        p, name, _ = model.predict(symbols)
        p0, _, _ = model.predict(symbols, disabled)
        losses.append(loss(p, outcome))
        baseline.append(loss(p0, outcome))
        if name and any(part in model.definitions for part in model.definitions[name]):
            nested += 1
    return {
        'bits_per_event': round(mean(losses), 6),
        'disabled_bits': round(mean(baseline), 6),
        'records': len(model.candidates),
        'peak_records': model.stats['peak_records'],
        'definitions': len(model.definitions),
        'nested_predictions': nested,
    }


def experiment(seed, independent=False):
    rng = random.Random(seed)
    model = Hierarchy(seed=seed)

    def sample():
        x, y, w = [rng.randrange(2) for _ in range(3)]
        outcome = rng.randrange(2) if independent else (x & y & w)
        return [f'x{x}', f'y{y}', f'w{w}'], outcome

    for _ in range(4000):
        model.learn(*sample())
    return {'seed': seed, **evaluate(model, (sample() for _ in range(2000)))}


def pressure_experiment(seed, limit=128):
    """Fill the pool, introduce a new relation, then reverse it in place."""
    rng = random.Random(seed)
    model = Hierarchy(limit=limit, seed=seed)
    for i in range(limit):
        for z in (0, 1):
            model.learn([f'a{i}', f'b{i}'], z)
    result = {'seed': seed, 'prefilled': len(model.candidates)}

    def sample(phase, i, flip):
        x, y = rng.randrange(2), rng.randrange(2)
        # Every distraction occurs just once, even across phase boundaries.
        return [f'x{x}', f'y{y}', f'noise-{phase}-{i}'], x ^ y ^ flip

    for flip, phase in enumerate(('initial', 'reversed')):
        for i in range(2000):
            model.learn(*sample(phase, i, flip))
        probes = (sample(phase, i, flip) for i in range(2000, 4000))
        result[phase] = evaluate(model, probes)
    return {**result, 'stats': dict(model.stats)}


if __name__ == '__main__':
    for seed in range(5):
        print('structured', experiment(seed))
        print('independent', experiment(seed, independent=True))
        print('pressure', pressure_experiment(seed))
