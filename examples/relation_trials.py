"""First held-out sum and subtraction trials with a persistence baseline."""
import json
import random
from pattern_lab.relations import RelationDiscovery, Value


def run(seed, op):
    rng = random.Random(seed)
    model = RelationDiscovery()
    value = lambda x: Value('scalar', 'items', '', x)
    train = [(rng.randint(-10, 10), rng.randint(-10, 10)) for _ in range(100)]
    def target(a, b):
        return a+b if op == 'add' else a-b
    online = 0
    for a, b in train:
        online += model.predict(value(a), value(b)).data == target(a, b)
        model.observe(value(a), value(b), value(target(a, b)))
    correct = baseline = 0
    for _ in range(100):
        a, b = rng.randint(11, 20), rng.randint(-20, -11)
        correct += model.predict(value(a), value(b)).data == target(a, b)
        baseline += model.last == target(a, b)
    return dict(seed=seed, target=op, learned=model.selected, online=online,
                heldout=correct, persistence=baseline)


if __name__ == '__main__':
    print(json.dumps([run(seed, op) for op in ('add', 'subtract') for seed in range(20)], indent=2))
