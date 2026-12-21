"""Paired unannounced changes, exact return and isolated bad feedback."""
import json
import random

from examples.context_transfer import teach
from pattern_lab.model_reuse import AdaptiveMemory, ModelReuse


def run(seed):
    rng = random.Random(seed)
    indices = rng.sample(range(12), 12)
    groups = [indices[i:i+2] for i in range(0, 10, 2)]
    models = [teach(12, group)[0] for group in groups]
    rng.shuffle(models)
    learners = dict(fixed=ModelReuse(13, models), adaptive=AdaptiveMemory(13, models),
                    no_archive=AdaptiveMemory(13, models, archive_limit=0))
    blocks = []
    for step, fields in enumerate((groups[0], groups[1]+groups[2], indices[10:],
                                   groups[0], groups[0], groups[0])):
        if step < 4:
            labels = rng.sample(range(2**len(fields)), 2**len(fields))
            if step == 0:
                original = labels
        else:
            labels = original
        scores = {name: [0, 0, 0] for name in learners}
        for i in range(160):
            state = tuple(rng.randrange(2) for _ in indices) + (1,)
            label = labels[sum(state[j] << k for k, j in enumerate(fields))]
            feedback = (label + 1) % len(labels) if step == 5 and i % 11 == 0 else label
            for name, learner in learners.items():
                scores[name][0 if i < 32 else 1 if i < 96 else 2] += learner.predict(state) == label
                if i < 96:
                    learner.observe(state, feedback)
        blocks.append(dict(scores=scores, changes=learners['adaptive'].changes,
                           recalls=learners['adaptive'].recalls,
                           same_labels=labels == original))
    return dict(seed=seed, blocks=blocks)


if __name__ == '__main__':
    print(json.dumps([run(seed) for seed in range(120, 140)], indent=2))
