"""Select reusable projections from recent labeled experience."""
from collections import deque
from itertools import combinations

from .transition_policy import ContextModel


class ModelReuse:
    def __init__(self, width, models=(), window=48, primitives=True):
        if width < 1 or window < 2:
            raise ValueError('invalid width or window')
        self.width = width
        self.parts = {}
        for model in models:
            if model.width != width:
                raise ValueError('incompatible observation width')
            fields = tuple(sorted(set(model.fields)))
            if any(i < 0 or i >= width for i in fields):
                raise ValueError('invalid field')
            if fields:
                self.parts[fields] = model
        if primitives:
            for i in range(width):
                self.parts.setdefault((i,), ContextModel(width, (i,)))
        self.memory = deque(maxlen=window)
        self.selected = ()
        self.table = {}

    def encode(self, state):
        if len(state) != self.width:
            raise ValueError('incompatible observation width')
        return tuple(self.parts[part](state) for part in self.selected)

    def predict(self, state):
        return self.table.get(self.encode(state))

    def observe(self, state, label):
        if len(state) != self.width:
            raise ValueError('incompatible observation width')
        self.memory.append((tuple(state), label))
        # Latest feedback wins on identical observations. Represent each
        # disagreement by a bit mask of fields that could distinguish it.
        rows = dict(self.memory)
        conflicts = {sum(1 << i for i, (x, y) in enumerate(zip(a, b)) if x != y)
                     for (a, x), (b, y) in combinations(rows.items(), 2) if x != y}
        chosen = []
        masks = {part: sum(1 << i for i in part) for part in self.parts}
        while conflicts and masks:
            scores = {part: sum(bool(mask & c) for c in conflicts)
                      for part, mask in masks.items()}
            # Reward coverage, with a mild cost for extra input fields.
            best = max(scores, key=lambda p: (scores[p] ** 2 / len(p), -len(p)))
            if not scores[best]:
                break
            chosen.append(best)
            mask = masks.pop(best)
            conflicts = {c for c in conflicts if not c & mask}
        self.selected = tuple(chosen)
        self.table = {self.encode(s): y for s, y in self.memory}
