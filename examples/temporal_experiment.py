"""Frozen delayed cue/mark recognition using the live sensory learner.

The learner observes sequences of raw text, unrelated sensor readings and a
binary grid. The benchmark's answer key is used only to construct the training
pairs and score later episodes. No correctness label enters the learner.
"""
import random
import sqlite3
from collections import Counter

from pattern_lab.sensory_lab import SensoryLab


MARKS = (
    '#..\n#..\n###',
    '.#.\n###\n.#.',
)


def episode(lab, cue, mark, noise, *, learn, disabled=(), crossed_streams=False):
    lab.temporal.reset_stream('cue')
    lab.temporal.reset_stream('scene')
    stream = 'cue' if crossed_streams else 'scene'
    lab.observe(text=cue, stream=stream, learn=learn, disabled_temporal=disabled)
    for reading in noise:
        lab.observe(sensors=[reading], stream=stream, learn=learn,
                    disabled_temporal=disabled)
    return lab.observe(image=mark, stream='scene', learn=learn,
                       disabled_temporal=disabled)


def grounded_ids(lab):
    return {
        name for name, leaves in lab.temporal.signatures.items()
        if any(offset < 0 and model.startswith('text:') for offset, model in leaves)
        and any(offset == 0 and model.startswith('vision:') for offset, model in leaves)
    }


def run(seed):
    rng = random.Random(seed)
    cues = rng.sample('abcdefghijklmnopqrstuvwxyz', 2)
    with sqlite3.connect(':memory:') as db:
        lab = SensoryLab(db)
        schedule = [(target, delay) for target in range(2) for delay in range(1, 4)] * 30
        rng.shuffle(schedule)
        for target, delay in schedule:
            episode(lab, cues[target], MARKS[target],
                    [rng.choice((.2, .8)) for _ in range(delay - 1)], learn=True)

        # Exercise the same checkpoint loader used by the live engine.
        lab = SensoryLab(db)
        grounded = grounded_ids(lab)
        disabled = frozenset(lab.temporal.rules)
        scores = Counter()
        trials = [(target, delay, valid) for target in range(2) for delay in range(1, 4)
                  for valid in (False, True)] * 10
        rng.shuffle(trials)
        state_before = db.execute('SELECT data FROM sensory_state').fetchone()[0]
        for target, delay, valid in trials:
            noise = [rng.choice((.2, .8)) for _ in range(delay - 1)]
            cue = cues[target if valid else 1 - target]
            result = episode(lab, cue, MARKS[target], noise, learn=False)
            matched = any(firing['model_id'] in grounded for firing in result['temporal_firings'])
            scores['correct'] += matched == valid
            scores['true_positives'] += matched and valid
            scores['false_positives'] += matched and not valid
            ablated = episode(lab, cue, MARKS[target], noise, learn=False, disabled=disabled)
            scores['ablated'] += (any(f['model_id'] in grounded
                                     for f in ablated['temporal_firings']) == valid)
            isolated = episode(lab, cue, MARKS[target], noise, learn=False, crossed_streams=True)
            scores['cross_stream_firings'] += any(f['model_id'] in grounded
                                                 for f in isolated['temporal_firings'])
        assert db.execute('SELECT data FROM sensory_state').fetchone()[0] == state_before
        return {**scores, 'trials': len(trials), 'grounded_models': len(grounded),
                'temporal_models': len(lab.temporal.rules),
                'maximum_leaves': max((len(leaves) for leaves in lab.temporal.signatures.values()), default=0)}


if __name__ == '__main__':
    for seed in range(5):
        print(f'seed={seed} {run(seed)}', flush=True)
