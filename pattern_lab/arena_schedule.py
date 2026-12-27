"""Reproducible room layouts independent of learner choices and completion time."""
from dataclasses import dataclass
import random

from .world import ROOM_WIDTH, RoomCondition, RoomWorld


@dataclass(frozen=True)
class Trial:
    world: RoomWorld
    condition: RoomCondition
    actions: tuple


def block(mode, delayed, reverse, profile, seed, index, cycle):
    # Keep the original cue vocabulary, so unfamiliar geometry can be
    # evaluated without simultaneously substituting a new language.
    if profile == 'classic':
        rng = random.Random(42)
        width = ROOM_WIDTH
        positions = (1, 2, 3)
    else:
        rng = random.Random(f'{profile}/{seed}/{index}')
        # Even layouts never occur during ordinary varied runs.
        # Match geometry across control changes. Each group of three
        # cycles contains every width, in a seeded random order.
        widths = [6, 8, 10] if profile == 'transfer' else [5, 7, 9]
        layout = random.Random(f'{profile}/{seed}/layout/{cycle // len(widths)}')
        layout.shuffle(widths)
        width = widths[cycle % len(widths)]
        positions = layout.sample(range(1, width - 1), 3)
    world = RoomWorld(42, mode, reverse, width=width)
    conditions = [RoomCondition(t, side, p if mode == 'movement' else width // 2, delayed)
                  for p in positions for side in range(2) for t in range(2)]
    rng.shuffle(conditions)
    trials = []
    for condition in conditions:
        actions = list(world.actions)
        if profile != 'classic':
            rng.shuffle(actions)
        trials.append(Trial(world, condition, tuple(actions)))
    return trials
