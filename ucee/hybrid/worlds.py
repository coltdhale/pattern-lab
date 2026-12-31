"""Repeated, paired lifetimes with no answer, rule or change signal in observations."""
import asyncio
import json
import os
from random import Random
from time import monotonic
from nextlab.model import OPS
from nextlab.synthesis import execute, signature
from .resident import Replica
from .rules import champion

PILOT = tuple(range(82601, 82613))
MODES = ('native', 'equation', 'rules', 'fixed', 'hybrid', 'exclude', 'adaptive')
SEEDS = tuple(range(96011, 96035))
PHASES = (('initial', 12, 4, 0), ('transfer', 8, 8, 0),
          ('change', 12, 8, 1), ('return', 8, 8, 0), ('random', 8, 8, None))


def world(seed):
    rng = Random(seed)
    bank = {}
    for _ in range(128):
        word = ''.join(rng.choices(OPS, k=4))
        bank[signature(word)] = word
        if len(bank) == 4:
            break
    if len(bank) != 4:
        raise ValueError('Missing alternatives')
    for phase, count, width, correct in PHASES:
        for _ in range(count):
            # No two buttons can have the same effect. All four alternatives
            # have the same generating grammar. Button assignments are shuffled.
            for attempt in range(128):
                x = tuple(rng.randrange(11) for _ in range(width))
                effects = [execute(w, x) for w in bank.values()]
                if len(set(effects)) == 4:
                    break
            else:
                raise ValueError('Ambiguous menu')
            target = effects[correct if correct is not None else rng.randrange(4)]
            rng.shuffle(effects)
            labels = 'abcd' if width == 4 else 'wxyz'
            yield phase, x, dict(zip(labels, effects)), target


async def lifetime(c, mode, seed):
    log = []
    started = monotonic()
    async with Replica(c, mode, seed) as kev:
        memory = kev.adviser.memory
        for phase, x, options, target in world(seed):
            action = await kev.choose(x, options)
            prior = memory.hypotheses
            success = options[action] == target
            await kev.rate(success)
            log.append(dict(phase=phase, action=action, success=success, before=prior,
                            advice=kev.adviser.trace, changes=memory.changes, work=memory.units))
        return dict(mode=mode, seed=seed, steps=log, calls=memory.calls, units=memory.units,
                    seconds=round(monotonic()-started, 4))


async def run(seeds, control=False):
    candidate = champion()
    for seed in seeds:
        modes = MODES[:5] if seed in PILOT else MODES
        for mode in ('plain',) if control else modes:
            result = await lifetime(candidate, mode, seed)
            print(json.dumps(dict(**result, candidate=candidate.identity, image=os.getenv('KEV_IMAGE_ID')),
                             separators=(',', ':'), allow_nan=False), flush=True)


if __name__ == '__main__':
    import sys
    control = sys.argv[1:] == ['plain']
    seeds = SEEDS if control else PILOT if sys.argv[1:] == ['pilot'] else [int(x) for x in sys.argv[1:]] or SEEDS
    if not set(seeds).issubset(SEEDS + PILOT) or len(set(seeds)) != len(seeds):
        raise ValueError('Choose a subset of the predefined seeds')
    asyncio.run(run(seeds, control))
