"""Attempt the long-term challenges with one continuously learning, disposable copy."""
import argparse
import asyncio
from contextlib import closing
import json
from pathlib import Path
import random
import sqlite3
import tempfile

from pattern_lab.arena import rest
from pattern_lab.arena_checkpoint import EpisodeDB
from pattern_lab.associations import Associations
from pattern_lab.intelligence_tasks import TASKS, problem
from pattern_lab.live import LiveEngine


def random_trial(name, seed, index):
    rng = random.Random(f'comparison/{name}/{seed}/{index}')
    game = problem(name, seed, index)
    turn = next(game)
    while turn.actions:
        try:
            turn = game.send(rng.choice(turn.actions))
        except StopIteration as finished:
            return finished.value['success']
    return None


async def play(engine, events, name, seed, index):
    game = problem(name, seed, index)
    turn = next(game)
    steps = []
    stream = 'session'

    async def rate(step, reward, terminal=False, success=None):
        await engine.feedback(stream, step['decision_id'], reward, terminal=terminal, success=success)
        step['reward'] = reward
        while engine.decisions.episodes.pending():
            engine.decisions.episodes.resume()

    while True:
        events.clear()
        await engine.submit(**turn.inputs, stream=stream, reset_context=not steps or turn.reset,
                            actions=list(turn.actions) or None)
        await engine.queue.join()
        error = next((e for e in events if e['type'] == 'processing_error'), None)
        if error:
            raise RuntimeError(error['detail'])
        decision = next(e for e in events if e['type'] == 'live_decision')
        reply = next((e['text'] for e in events if e['type'] == 'output'), None)
        response = decision['action'] if turn.actions else reply
        step = dict(inputs=turn.inputs, actions=turn.actions, response=response,
                    decision_id=decision['decision_id'], reason=decision['decision'],
                    source=decision['strategy'])
        steps.append(step)
        try:
            after = game.send(response)
        except StopIteration as finished:
            verdict = finished.value
            break
        if turn.actions and not after.reset:
            await rate(step, after.cost)
        turn = after
    # Neither half of a contrast pair sees the other's score before answering.
    if 'member_correct' in verdict:
        for member, correct in zip(steps, verdict['member_correct'], strict=True):
            await rate(member, 1 if correct else -1, True, correct)
    elif turn.actions:
        passed = verdict['success']
        await rate(step, 1 if passed else -1, True, passed)
    elif verdict['success'] is not None:
        await rate(steps[0], 1 if verdict['success'] else -1, terminal=None)
    return dict(task=name, seed=seed, index=index, result=verdict,
                random_success=random_trial(name, seed, index), steps=steps)


async def run(connection, tasks, rounds, seed):
    events = []
    async def publish(event):
        events.append(event)

    db = EpisodeDB(connection)
    engine = LiveEngine(db, Associations(db), publish, cooldown=0,
                        background_credit=False, allow_external=False)
    engine.defer_sensory_checkpoint = True
    await engine.start()
    try:
        for index in range(rounds):
            for name in tasks:
                with db.episode():
                    record = await play(engine, events, name, seed, index)
                    rest(engine, replay=True)
                print(json.dumps(record, separators=(',', ':')), flush=True)
    finally:
        await engine.stop()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--task', choices=['all', *TASKS], default='all')
    parser.add_argument('--rounds', type=int, default=4, choices=range(1, 101), metavar='1..100')
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--memory', type=Path, help='Optional starting memory. Only the copy gets feedback.')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(dir='/data') as folder, closing(
            sqlite3.connect(Path(folder) / 'copy.sqlite3')) as db:
        if args.memory:
            with closing(sqlite3.connect(args.memory.resolve().as_uri() + '?mode=ro', uri=True)) as source:
                source.backup(db)
        asyncio.run(run(db, TASKS if args.task == 'all' else [args.task], args.rounds, args.seed))
