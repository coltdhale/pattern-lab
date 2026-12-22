"""Compare memory horizons with the previous fixed switch and recall policy."""
import json
import random

from pattern_lab.continual_relations import ContinualRelations, EvidenceRelations
from pattern_lab.relations import Value


def run(seed, noisy):
    rng = random.Random(seed)
    ports = rng.sample(list('abcdef'), 6)
    agents = {'fixed': ContinualRelations(ports), 'evidence': EvidenceRelations(ports)}
    rows = []
    for phase in (0, 1, 2, 0, 2, 1):
        counts = {k: [0, 0, 0] for k in agents}
        start = rng.randint(49, 60)
        length = rng.randint(3, 8)
        horizons = set()
        for i in range(128):
            vals = [rng.randint(-20, 20) for p in ports]
            inputs = {p: Value('scalar', 'items', '', v) for p,v in zip(ports,vals)}
            a,b,c,d,e,_ = vals
            answers = (a+b,c-a-b,d-e)
            clean = answers[phase]
            feedback = answers[(phase+1)%3] if noisy and start <= i < start+length else clean
            for k, agent in agents.items():
                prediction = agent.issue(inputs) if i < 96 else agent.predict(inputs)
                counts[k][0 if i < 16 else 1 if i < 96 else 2] += prediction.data == clean
                if i < 96:
                    agent.resolve(Value('scalar','items','',feedback))
            horizons.add(agents['evidence'].horizon)
        rows.append(dict(scores=counts,horizons=sorted(horizons)))
    return rows


if __name__ == '__main__':
    print(json.dumps([dict(seed=s, clean=run(s,False), noisy=run(s,True))
                      for s in range(320,340)],indent=2))
