"""Bounded switch-and-target room with an evaluator-owned answer key."""
from dataclasses import dataclass
import random

from .world import MARKS

ACTIONS = ('left', 'right', 'interact', 'wait')


@dataclass(frozen=True)
class Observation:
    image: str
    cue: str
    position: int
    switch_on: bool
    carried: bool
    door_open: bool
    feedback: str = ''


class ChallengeWorld:
    def __init__(self, seed=0, reverse=False, width=5, swap=False):
        if width < 5:
            raise ValueError('room requires at least five positions')
        self.width, self.reverse, self.swap = width, reverse, swap
        self.words = tuple(random.Random(seed).sample(('mip', 'zav', 'tor', 'lek'), 2))
        self.done = True

    def reset(self, seed):
        rng = random.Random(seed)
        self.target = rng.randrange(2)
        self.left_mark = rng.randrange(2)
        self.position = rng.randrange(1, self.width - 1)
        self.switch_on = self.carried = self.door_open = False
        self.steps = 0
        self.selecting = False
        self.done = False
        return self.observe()

    def observe(self, feedback=''):
        left = self.left_mark ^ int(self.swap)
        image = '\n'.join(a + '.' + b for a, b in zip(MARKS[left], MARKS[1-left]))
        return Observation(image, self.words[self.target], self.position, self.switch_on,
                           self.carried, self.door_open, feedback)

    def step(self, action):
        if self.done or action not in ACTIONS:
            raise ValueError('invalid or completed action')
        self.steps += 1
        reward, message = -.02, ''
        if action in ('left', 'right') and not self.selecting:
            delta = (-1 if action == 'left' else 1) * (-1 if self.reverse else 1)
            self.position = max(0, min(self.width - 1, self.position + delta))
        elif action == 'interact':
            if self.position == 0 and not self.switch_on:
                self.switch_on, message = True, 'switch activated'
            elif self.position == self.width - 1 and self.switch_on and not self.door_open:
                self.door_open, message = True, 'door opened'
            elif self.position == self.width - 1 and self.door_open:
                # Both marks are visible at the door. Selection is a separate action.
                message = 'choose the left or right mark'
                self.selecting = True
            elif self.position == 0 and self.carried:
                self.done, reward, message = True, 1., 'goal complete'
            else:
                message = 'nothing changed'
        if getattr(self, 'selecting', False) and action in ('left', 'right'):
            side = (action == 'right')
            actual_left = self.left_mark ^ int(self.swap)
            if side == (self.target != actual_left):
                self.carried, message = True, 'object acquired'
            else:
                reward, message = -.2, 'wrong object'
            self.selecting = False
        if self.steps >= 32 and not self.done:
            self.done, reward, message = True, -1., 'time limit'
        return self.observe(message), reward, self.done
