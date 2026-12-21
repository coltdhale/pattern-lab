"""Switch tasks without telling the selector when the labels change."""
import json
import random
from examples.context_transfer import teach
from pattern_lab.model_reuse import ModelReuse


def run(seed):
    rng = random.Random(seed)
    indices = rng.sample(range(12), 12)
    groups = [indices[i:i+2] for i in range(0, 10, 2)]
    models = [teach(12, group)[0] for group in groups]
    rng.shuffle(models)
    learners = dict(reuse=ModelReuse(13, models), fresh=ModelReuse(13),
                    transferred_only=ModelReuse(13, models, primitives=False))
    blocks = []
    for fields in (groups[0], groups[1] + groups[2], indices[10:], groups[0]):
        labels = rng.sample(range(2**len(fields)), 2**len(fields))
        scores = {name: [0, 0, 0] for name in learners}
        for i in range(160):
            state = tuple(rng.randrange(2) for _ in indices) + (1,)
            label = labels[sum(state[j] << k for k, j in enumerate(fields))]
            for name, learner in learners.items():
                scores[name][0 if i < 32 else 1 if i < 96 else 2] += learner.predict(state) == label
                if i < 96:
                    learner.observe(state, label)
        blocks.append(dict(target=fields, scores=scores,
                           selected={k: v.selected for k, v in learners.items()}))
    return dict(seed=seed, sources=[m.fields for m in models], blocks=blocks)


if __name__ == '__main__':
    print(json.dumps([run(seed) for seed in range(120, 130)], indent=2))
