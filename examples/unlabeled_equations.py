"""Private five-port generator, early ambiguity and prospective masking."""
import json
import random
from pattern_lab.relation_search import EquationSearch
from pattern_lab.relations import Value


def trial(seed, independent):
    rng = random.Random(seed)
    ports = rng.sample(range(100000), 5)
    learner = EquationSearch(ports)
    def frame(low, high, copied=False):
        v = {p: rng.randint(low, high) for p in ports}
        if not independent:
            v[ports[2]] = v[ports[0]] + v[ports[1]]
            if copied:
                v[ports[3]] = v[ports[0]]
        return {p: Value('scalar','items','',x) for p,x in v.items()}
    nominated = None
    for i in range(128):
        if learner.equation:
            break
        if learner.candidate:
            missing = learner.candidate[learner.checked % 3]
            values = frame(-20, 20)
            target = values.pop(missing)
            learner.issue_check(missing, values)
            learner.resolve(target)
        else:
            learner.observe(frame(-20, 20, copied=i < 12))
            if learner.candidate:
                nominated = i+1
    correct = [0, 0, 0]
    for i in range(120):
        missing = ports[i%3]
        values = frame(30, 80)
        target = values.pop(missing)
        correct[i%3] += learner.predict(missing, values).data == target.data
    return dict(seed=seed, independent=independent, nominated=nominated,
                equation=learner.equation, true_ports=ports[:3], correct=correct)


if __name__ == '__main__':
    print(json.dumps([trial(i, control) for control in (False, True)
                      for i in range(260,280)], indent=2))
