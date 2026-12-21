"""Transfer a learned context projection from control changes to symbol naming."""
import json
import random
from pattern_lab.transition_policy import LearnedScope


def run(seed, size):
    rng = random.Random(seed)
    relevant = rng.sample(range(2 * size), size)
    model, contexts, distractor = teach(2 * size, relevant, seed)
    return evaluate(seed, size, rng, relevant, model, contexts, distractor)


def teach(width, relevant, seed=0):
    policy = LearnedScope(('a', 'b'), seed)
    contexts = [tuple(int(i == bit) for i in range(width))
                for bit in [None] + relevant]
    # Irrelevant fields vary together in additional source observations.
    # They never trigger a changed outcome relative to the all-zero case.
    distractor = tuple(int(i not in relevant) for i in range(width))
    for context in contexts + [distractor]:
        for action, end in [('a', 2), ('b', 0)]:
            policy.observe(context + (1,), action, 0, context + (end,))
    # Reverse only the all-zero case. Revisit every single-feature contrast.
    for i, context in enumerate(contexts):
        policy.observe(context + (1,), 'a', 0, context + (2 if i else 0,))
    policy.observe(distractor + (1,), 'a', 0, distractor + (0,))
    model, = policy.models().values()
    return model, contexts, distractor


def evaluate(seed, size, rng, relevant, model, contexts, distractor):
    width = 2 * size
    random_fields = rng.sample(range(width), len(model.fields))
    names = list(range(len(contexts)))
    rng.shuffle(names)
    varied = [i for i in range(width) if any(c[i] for c in contexts + [distractor])]
    results = {}
    for name, encode in [('learned', model), ('full', tuple),
                         ('varied', lambda s: tuple(s[i] for i in varied)),
                         ('random', lambda s: tuple(s[i] for i in random_fields))]:
        table = {encode(c + (1,)): label for c, label in zip(contexts, names)}
        correct = 0
        for c, label in zip(contexts, names):
            changed = tuple(v if i in relevant else 1 for i, v in enumerate(c))
            correct += table.get(encode(changed + (1,))) == label
        results[name] = correct
    return dict(seed=seed, size=size, exact=set(relevant) == set(model.fields),
                selected=len(model.fields), trials=len(contexts), **results)


if __name__ == '__main__':
    print(json.dumps([run(seed, size) for size in (1, 4, 8, 16, 40, 64)
                      for seed in range(110, 120)], indent=2))
