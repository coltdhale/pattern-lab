"""Compare memory horizons with the previous fixed switch and recall policy."""
import argparse
import json
import random

from pattern_lab.continual_relations import ContinualRelations, EvidenceRelations, ProvisionalRelations
from pattern_lab.relations import Value


def run(seed, noisy, provisional=False, late_burst=False):
    rng = random.Random(seed)
    ports = rng.sample(list('abcdef'), 6)
    agents = {'fixed': ContinualRelations(ports), 'evidence': EvidenceRelations(ports)}
    if provisional:
        agents["provisional"] = ProvisionalRelations(ports)
    rows = []
    for phase in (0, 1, 2, 0, 2, 1):
        counts = {k: [0, 0, 0] for k in agents}
        start = rng.randint(49, 60)
        length = rng.randint(3, 8)
        if late_burst:
            start = 96 - length
        stored_correct = dict.fromkeys(agents, 0)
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
                if i >= 96 and agent.active is not None:
                    stored_correct[k] += prediction.data == clean
                if i < 96:
                    agent.resolve(Value('scalar','items','',feedback))
            horizons.add(agents['evidence'].horizon)
        row = dict(scores=counts, horizons=sorted(horizons))
        if provisional:
            row["frozen_correct_from_storage"] = stored_correct
        rows.append(row)
    return rows


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--first-seed", type=int, default=320)
    parser.add_argument("--seeds", type=int, default=20)
    parser.add_argument("--provisional", action="store_true")
    parser.add_argument("--late-burst", action="store_true")
    args = parser.parse_args()
    print(json.dumps([dict(seed=s, clean=run(s, False, args.provisional), noisy=run(s, True, args.provisional, args.late_burst))
                      for s in range(args.first_seed, args.first_seed + args.seeds)],indent=2))
