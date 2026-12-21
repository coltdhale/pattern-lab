"""Learn a sum, use its definition in a held-out capacity computation."""
import json
import random
from pattern_lab.relations import RelationDiscovery, Value
from pattern_lab.relation_graph import Definition, RelationGraph


def value(n):
    return Value('scalar', 'items', '', n)


def run(seed):
    rng = random.Random(seed)
    learner = RelationDiscovery()
    for _ in range(100):
        a, b = rng.randrange(10), rng.randrange(10)
        learner.predict(value(a), value(b))
        learner.observe(value(a), value(b), value(a+b))
    graph = RelationGraph(pending_limit=4)
    graph.add(Definition('learned', learner.selected, (('input', 'a'), ('input', 'b'))))
    graph.add(Definition('remaining', 'subtract', (('input', 'capacity'), ('model', 'learned'))))
    successes = failures_masked = 0
    trace = None
    for i in range(100):
        a, b = rng.randrange(10, 20), rng.randrange(10, 20)
        capacity = rng.randrange(40, 60)
        inputs = dict(a=value(a), b=value(b), capacity=value(capacity))
        prediction = graph.issue(str(i), 'remaining', inputs)
        masked, _ = graph.evaluate('remaining', inputs, disabled=('learned',))
        _, path = graph.evaluate('remaining', inputs)
        successes += graph.resolve(str(i), value(capacity - a - b))
        failures_masked += masked.reason is not None
        if trace is None:
            trace = dict(a=a, b=b, capacity=capacity, forecast=prediction.data,
                         path=[(name, item.data) for name, item in path])
    return dict(seed=seed, selected=learner.selected, correct=successes,
                masked_abstentions=failures_masked, trace=trace)


if __name__ == '__main__':
    print(json.dumps([run(seed) for seed in range(20)], indent=2))
