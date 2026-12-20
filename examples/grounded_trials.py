"""Run the bounded developmental trials using synthetic observations only."""
import json
import random
import sqlite3
from collections import Counter
from .flat_grounding_control import FlatControl
from .transfer_experiment import GLYPHS, WORDS, pairs
from pattern_lab.grounding import Grounding
from pattern_lab.transfer import GroundedDescriptions
from pattern_lab.grounded_session import GroundedSessions


def scene(ids, rng, scale=1, touching=False, remote=False):
    left = rng.randrange(8, 12) if remote else rng.randrange(4)
    top = rng.randrange(4, 7) if remote else rng.randrange(3)
    gap = '' if touching else '.' * rng.randrange(1, 4)
    ink = []
    for y in range(3):
        row = gap.join(''.join(c * scale for c in GLYPHS[i][y]) for i in ids)
        ink.extend(['.' * left + row] * scale)
    return '\n'.join(['.' * len(ink[0])] * top + ink), left


def transfer(seed, kind, reverse):
    rng = random.Random(seed+31)
    names = list(WORDS)
    rng.shuffle(names)
    train, val, test = pairs(seed+91, kind)
    graph, broken, primitive = Grounding(), Grounding(), GroundedDescriptions()
    for repeat in range(20):
        order = list(range(8))
        rng.shuffle(order)
        for i, wrong in enumerate(order):
            image, _ = scene([i], rng)
            graph.teach(image, names[i])
            broken.teach(image, names[wrong])
            primitive.observe(image, names[i])

    def caption(pair):
        return ' '.join(names[i] for i in (pair[::-1] if reverse else pair))

    for repeat in range(40):
        for pair in train:
            image, _ = scene(pair, rng)
            graph.teach(image, caption(pair))
            broken.teach(image, caption(pair))
            primitive.observe(image, caption(pair))

    flat = FlatControl(graph)
    scores = {}
    for label, family, scale, touching, remote in (
        ('familiar', train, 1, False, False), ('validation', val, 1, False, False),
        ('test', test, 1, False, False), ('touching', test, 1, True, False),
        ('relocated', test, 1, False, True), ('double', test, 2, False, True)):
        counts = Counter()
        for pair in family:
            for trial in range(20):
                image, left = scene(pair, rng, scale, touching, remote)
                side = trial % 2
                occupied_columns = [x for x in range(len(image.splitlines()[0]))
                                    if any(row[x] == '#' for row in image.splitlines())]
                target_x = occupied_columns[side * 3 * scale]
                expected = caption(pair)
                chosen = graph.decision(image)
                counts.update({'total': 1, 'describe': chosen['text'] == expected,
                               'baseline': primitive.predict(image) == expected,
                               'flat': flat.decision(image)['text'] == expected,
                               'shuffled': broken.decision(image)['text'] == expected,
                               'masked': graph.decision(image, disabled={'g0'})['text'] == expected,
                               'select': graph.decision(image, names[pair[side]]).get('x') == target_x})
                # The listener sees only the message and its own shuffled object list.
                choices = list(range(8))
                rng.shuffle(choices)
                decoded = [next((i for i in choices if names[i] == word), None)
                           for word in (chosen['text'] or '').split()]
                counts['listener'] += decoded == list(pair[::-1] if reverse else pair)
        scores[label] = dict(counts)
    return dict(seed=seed, split=kind, reverse=reverse, scores=scores)


def consolidation(mode):
    db = sqlite3.connect(':memory:')
    sessions = GroundedSessions(db)
    clock = 0
    def teach(i, word):
        nonlocal clock
        clock += 1
        sessions.step('room', str(clock), '\n'.join(GLYPHS[i]), word)
    for i in range(8):
        for _ in range(48):
            teach(i, WORDS[i])
    sessions.consolidate(mode)
    for _ in range(32):
        teach(0, 'changed')
    report = sessions.consolidate(mode)
    restored = Grounding(**GroundedSessions(db).status('room')['model'])
    scores = [restored.decision('\n'.join(g))['text'] for g in GLYPHS]
    db.close()
    return dict(mode=mode, dream=report, adapted=scores[0] == 'changed',
                retained=sum(x == y for x, y in zip(scores[1:], WORDS[1:])))


if __name__ == '__main__':
    print(json.dumps({'runs': [transfer(s, k, r) for s in range(101, 106)
                               for k in ('strict', 'ordered') for r in (False, True)],
                      'memory': [consolidation(m) for m in ('off', 'replay', 'structural')]},
                     indent=2))
