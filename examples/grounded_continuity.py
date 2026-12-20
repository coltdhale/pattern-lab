"""Persistent stream, feedback timing and transfer probes for the grounded API core."""
import argparse
import json
import os
import random
import sqlite3
import tempfile
import time
from .grounded_trials import scene
from .transfer_experiment import WORDS
from pattern_lab.grounded_session import GroundedSessions


def continuous(path, restart, steps=10000):
    db = sqlite3.connect(path)
    store = GroundedSessions(db)
    rng = random.Random(126)
    actions = []
    latencies = []
    interruptions = omissions = 0
    for tick in range(steps):
        if restart and tick == steps // 2:
            db.close()
            db = sqlite3.connect(path)
            store = GroundedSessions(db)
        session = ('a', 'b')[tick % 2]
        index = tick // 2
        words = WORDS if session == 'a' else WORDS[::-1]
        if index < 8:
            pair = [index]
        elif index % 2:
            pair = rng.sample(range(8), 2)
        else:
            pair = rng.sample(range(8), 1)
        image, _ = scene(pair, rng)
        caption = ' '.join(words[i] for i in pair)
        teaching = index < 32
        start = time.monotonic()
        decision, _ = store.step(session, str(tick), image, caption if teaching else None)
        if not teaching and 'speech_context' in decision:
            wanted = len(pair) == 2
            emitted = decision['action'] == 'emit'
            correct = decision['text'] == caption if wanted else not emitted
            store.feedback(session, str(tick), 1 if correct else -1)
            interruptions += emitted and not wanted
            omissions += not emitted and wanted
        latencies.append(time.monotonic() - start)
        actions.append((decision['action'], decision['text']))
    states = [store.status(s) for s in ('a', 'b')]
    db.close()
    return (actions, states), dict(steps=steps, interruptions=interruptions, omissions=omissions,
            p95_ms=round(1000*sorted(latencies)[int(.95*steps)], 3), db_bytes=os.path.getsize(path))


def transfer(seed, history, task):
    # Compare acquisition on two new uses of familiar words after passive naming.
    from pattern_lab.grounding import Grounding
    graph = Grounding()
    rng = random.Random(seed)
    words = list(WORDS)
    rng.shuffle(words)
    if history != 'fresh':
        for i in range(8):
            image, _ = scene([i], rng)
            graph.teach(image, words[i] if history == 'related' else 'legacy'+str(i))
    schedule = random.Random(seed+200)
    first = []
    curve = []
    for step in range(60):
        successes = 0
        for identity in range(8):
            pair = [identity, (identity + 1) % 8]
            schedule.shuffle(pair)
            scale = 2 if task == 'select' else 1
            image, left = scene(pair if task == 'select' else [identity], schedule, scale, True, True)
            if task == 'select':
                answer = graph.decision(image, words[identity])
                successes += answer.get('x') == left + pair.index(identity)*3*scale
            else:
                successes += graph.decision(image)['text'] == words[identity]
        curve.append(successes)
        if step == 0:
            first = successes
        if successes == 8:
            break
        i = step % 8
        image, _ = scene([i], schedule)
        graph.teach(image, words[i])
    return dict(seed=seed, task=task, history=history, initial=first,
                demonstrations=step if curve[-1]==8 else None, curve=curve)


def pressure():
    with tempfile.TemporaryDirectory() as directory:
        path = directory + '/pressure'
        _, stats = continuous(path, True, steps=40000)
        db = sqlite3.connect(path)
        store = GroundedSessions(db)
        before = store.status('a')
        try:
            store.step('a', 'over-budget', text='probe')
        except ValueError as exc:
            stats['stop_reason'] = str(exc)
        else:
            raise AssertionError('receipt limit failed')
        stats['rejected_without_update'] = before == store.status('a')
        db.close()
        return stats


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pressure', action='store_true')
    if parser.parse_args().pressure:
        print(json.dumps(pressure(), indent=2))
        raise SystemExit
    with tempfile.TemporaryDirectory() as d:
        original, stats = continuous(d+'/one', False)
        resumed, recovery = continuous(d+'/two', True)
        print(json.dumps(dict(uninterrupted=stats, resumed=recovery,
              identical=original == resumed, transfer=[transfer(s,h,t) for s in range(101,106)
              for t in ('select','name') for h in ('fresh','related','unrelated')]), indent=2))
