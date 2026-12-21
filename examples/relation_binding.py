"""Learn anonymous bindings, then discover an expression using the learned node."""
from dataclasses import asdict
import json
import random
from pattern_lab.relation_graph import RelationGraph
from pattern_lab.relation_search import ExpressionSearch
from pattern_lab.relations import Value


def trial(seed):
    rng = random.Random(seed)
    ports = [str(i) for i in rng.sample(range(10000), 6)]
    graph = RelationGraph()
    def sample(lo, hi):
        return {p: Value('scalar', 'items', '', rng.randint(lo, hi)) for p in ports}
    # Only the evaluator sees these roles and the hidden arithmetic.
    def outcome(x, stage):
        a, b, c = [x[p].data for p in ports[:3]]
        subtotal = a+b if seed % 2 else a-b
        return (subtotal, c-subtotal, rng.randint(-100, 100))[stage]
    results = []
    for stage, name in enumerate(('r1', 'r2', 'noise')):
        learner = ExpressionSearch(graph, ports, name)
        for _ in range(96):
            x = sample(-10, 10)
            if name in graph.definitions:
                break
            learner.issue(x)
            learner.resolve(Value('scalar', 'items', '', outcome(x, stage)))
        correct = masked = 0
        for _ in range(100):
            x = sample(21, 80)
            y = outcome(x, stage)
            if name in graph.definitions:
                correct += graph.evaluate(name, x)[0].data == y
                masked += graph.evaluate(name, x, disabled=('r1',))[0].data == y
        results.append(dict(definition=asdict(graph.definitions[name]) if name in graph.definitions else None,
                            correct=correct, masked_correct=masked))
    return dict(seed=seed, results=results)


if __name__ == '__main__':
    print(json.dumps([trial(i) for i in range(240, 260)], indent=2))
