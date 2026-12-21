"""Paired clean changes and bursts of incorrect training feedback."""
import json
import random

from pattern_lab.model_reuse import AdaptiveMemory, CalibratedMemory


class CautiousMemory(AdaptiveMemory):
    def evidence_needed(self):
        return 7


def run(seed, noisy, minimum=3):
    rng = random.Random(seed)
    arms = {'fixed': AdaptiveMemory(4), 'cautious': CautiousMemory(4), 'calibrated': CalibratedMemory(4)}
    blocks = []
    for block in range(6):
        rows = {k: dict(early=0, total=0, frozen=0, changes=0, peak=0) for k in arms}
        before = {k: a.changes for k, a in arms.items()}
        starts = [rng.randrange(28, 36), rng.randrange(56, 64), rng.randrange(84, 92)]
        bad = {i for start in starts for i in range(start, start + rng.randint(minimum, minimum + 3))}
        for i in range(144):
            state = tuple(rng.randrange(2) for _ in range(4))
            label = (state[0] + 2 * state[1] + block) % 4
            feedback = (label + 1) % 4 if noisy and i in bad else label
            for name, learner in arms.items():
                row = rows[name]
                correct = learner.predict(state) == label
                if i < 112:
                    row['early'] += correct and i < 16
                    row['total'] += correct
                    learner.observe(state, feedback)
                    row['peak'] = max(row['peak'], learner.evidence_needed())
                else:
                    row['frozen'] += correct
                row['changes'] = learner.changes - before[name]
        blocks.append(rows)
    return blocks


if __name__ == '__main__':
    print(json.dumps([dict(seed=s, clean=run(s, False), noisy=run(s, True),
                           longer=run(s, True, 7))
                      for s in range(140, 160)], indent=2))
