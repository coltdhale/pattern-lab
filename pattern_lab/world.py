"""Deterministic, finite two-target room for developmental learning experiments.

The evaluator owns target identities and the reward rule. A participant receives
only ordered sensory frames, a fixed action vocabulary and transition rewards.
"""
from dataclasses import dataclass
import random


MARKS = (('#..', '#..', '###'), ('.#.', '###', '.#.'))
ROOM_WIDTH = 5
MARK_CENTERS = ((1, 1), (5, 1))
CHOICE_ACTIONS = ('left', 'right', 'wait')
MOVEMENT_ACTIONS = ('left', 'right', 'touch', 'wait')


@dataclass(frozen=True)
class RoomFrame:
    image: str | None = None
    text: str | None = None
    sensors: tuple[float, ...] | None = None


@dataclass(frozen=True)
class RoomTransition:
    frames: tuple[RoomFrame, ...]
    reward: float
    done: bool
    success: bool = False


@dataclass(frozen=True)
class RoomCondition:
    """Private evaluator parameters for a balanced episode."""

    target: int
    target_side: int
    start: int = 2
    delayed: bool = False


class RoomWorld:
    def __init__(self, seed=0, mode='choice', reverse_controls=False, *, width=ROOM_WIDTH):
        if mode not in ('choice', 'movement'):
            raise ValueError('unknown room mode')
        if type(width) is not int or not ROOM_WIDTH <= width <= 32:
            raise ValueError('room width must be an integer from 5 to 32')
        self.width = width
        self.mode = mode
        self.actions = CHOICE_ACTIONS if mode == 'choice' else MOVEMENT_ACTIONS
        self.max_steps = 3 if mode == 'choice' else 2 * (width + 1)
        self.reverse_controls = reverse_controls
        self.cues = tuple(random.Random(seed).sample('abcdefghijklmnopqrstuvwxyz', 2))
        self.done = True

    def reset(self, seed=0, condition=None):
        rng = random.Random(seed)
        if condition is None:
            condition = RoomCondition(rng.randrange(2), rng.randrange(2),
                                      rng.randrange(1, self.width - 1))
        if (condition.target not in (0, 1) or condition.target_side not in (0, 1)
                or not 0 <= condition.start < self.width):
            raise ValueError('invalid room condition')
        self._target_side = condition.target_side
        self._cue = self.cues[condition.target]
        left = condition.target if condition.target_side == 0 else 1 - condition.target
        self._image = '\n'.join(a + '.' * (self.width - 4) + b for a, b in zip(MARKS[left], MARKS[1-left]))
        self._position = condition.start
        self._cue_revealed = not condition.delayed
        self.steps = 0
        self.done = False
        if condition.delayed:
            return (self._scene(),)
        # The cue is a separate input and disappears before the first choice.
        return RoomFrame(text=self._cue), self._scene()

    @property
    def position(self):
        return self._position

    def _scene(self):
        return RoomFrame(image=self._image,
                         sensors=(self._position / (self.width - 1),))

    def _terminal(self, success):
        self.done = True
        return RoomTransition((), 1.0 if success else -1.0, True, success)

    def step(self, action):
        if self.done:
            raise ValueError('episode is complete')
        if action not in self.actions:
            raise ValueError('action is outside this room vocabulary')
        self.steps += 1
        if action == 'wait':
            if not self._cue_revealed and self.steps < self.max_steps:
                self._cue_revealed = True
                return RoomTransition((RoomFrame(text=self._cue), self._scene()), -.03, False)
        elif action in ('left', 'right'):
            direction = -1 if action == 'left' else 1
            if self.reverse_controls:
                direction = -direction
            if self.mode == 'choice':
                return self._terminal(int(direction > 0) == self._target_side)
            self._position = max(0, min(self.width - 1, self._position + direction))
        elif action == 'touch':
            target_position = self._target_side * (self.width - 1)
            return self._terminal(self._position == target_position)
        if self.steps >= self.max_steps:
            return self._terminal(False)
        return RoomTransition((self._scene(),), -.03, False)
