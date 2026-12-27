"""Two identical pulses. Only their separation predicts which action pays.

The simulated clock permits paired experiments without sleeping. The resident
uses the host monotonic clock instead. Each learner receives its own rewards.
"""
import asyncio
import json
import random
import sqlite3

from pattern_lab.associations import Associations
from pattern_lab.live import LiveEngine


async def attempt(delays, timed, reverse=False):
    now = 0.
    db = sqlite3.connect(':memory:')
    choices = []

    async def record(event):
        if event['type'] == 'live_decision':
            choices.append(event['action'])

    def clock():
        return now, 1700000000 + now

    engine = LiveEngine(db, Associations(db), record, background_credit=False,
                        clock=clock if timed else None, allow_external=False)
    engine.defer_sensory_checkpoint = True
    await engine.start()
    outcomes = []
    try:
        for gap in delays:
            now += 8
            first = await engine.submit(sensors=[1.], actions=['watch'], goal='interval', reset_context=True)
            await engine.queue.join()
            await engine.feedback('rest', first['id'], 0., terminal=False)
            now += gap
            second = await engine.submit(sensors=[1.], actions=['amber', 'blue'], goal='interval')
            await engine.queue.join()
            expected = 'blue' if (gap > 2) ^ reverse else 'amber'
            success = choices[-1] == expected
            outcomes.append(int(success))
            await engine.feedback('rest', second['id'], 1. if success else -1., terminal=True, success=success)
    finally:
        await engine.stop()
        db.close()
    return outcomes


async def compare():
    for seed in range(10):
        rng = random.Random(200+seed)
        gaps = [rng.choice([1.35,5.25]) for _ in range(100)]
        row = dict(seed=seed+200, reversed=bool(seed%2), trials=len(gaps))
        for key in ('without_time','with_time'):
            outcomes = await attempt(gaps, key=='with_time', reverse=bool(seed%2))
            row[key] = dict(wins=sum(outcomes), first20=sum(outcomes[:20]), last20=sum(outcomes[-20:]))
        print(json.dumps(row))


if __name__ == '__main__':
    asyncio.run(compare())
