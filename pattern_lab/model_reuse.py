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


class AdaptiveMemory(ModelReuse):
    """Keep trusted mappings available while checking unexpected feedback."""

    def __init__(self, width, models=(), window=48, archive_limit=8):
        super().__init__(width, models, window)
        self.archive = deque(maxlen=archive_limit)
        self.recent = deque(maxlen=16)
        self.pending = []
        self.disputes = {}
        self.trusted = False
        self.changes = self.recalls = 0

    def evidence_needed(self):
        return 3

    def _recall(self):
        # Only use labels already received. Require a unique consistent map.
        if len(self.memory) < 5 or self.trusted:
            return
        matches = []
        for snapshot in self.archive:
            parts, table = snapshot
            if all(table.get(tuple(self.parts[p](s) for p in parts)) == y
                   for s, y in self.memory):
                matches.append(snapshot)
        if len(matches) == 1:
            self.selected, table = matches[0]
            self.table = table.copy()
            self.trusted = True
            self.recalls += 1

    def observe(self, state, label):
        prediction = self.predict(state)
        correct = prediction == label
        if self.trusted:
            # Never train a trusted map on a possible change. Missing entries
            # can be filled without changing its representation.
            key = self.encode(state)
            wrong = prediction is not None and not correct
            if correct:
                self.disputes.pop(key, None)
            elif wrong:
                previous, count = self.disputes.get(key, (None, 0))
                self.disputes[key] = (label, count + 1 if previous == label else 1)
            # A rare key can change consistently without causing a burst.
            if wrong and self.disputes[key][1] >= 3 and not self.pending:
                self.table[key] = label
                self.disputes.pop(key)
                return
            if self.pending or wrong:
                self.pending.append((tuple(state), label, prediction is not None and not correct))
                if sum(row[2] for row in self.pending) >= self.evidence_needed():
                    snapshot = (self.selected, self.table.copy())
                    if snapshot in self.archive:
                        self.archive.remove(snapshot)
                    self.archive.append(snapshot)
                    self.changes += 1
                    self.trusted = False
                    self.disputes.clear()
                    self.memory.clear()
                    self.recent.clear()
                    self.selected, self.table = (), {}
                    pending, self.pending = self.pending, []
                    for s, y, _ in pending:
                        super().observe(s, y)
                    self._recall()
                elif len(self.pending) >= self.evidence_needed() + 2:
                    self.pending.clear()
                return
            if prediction is None and len(self.table) < self.memory.maxlen:
                self.table[self.encode(state)] = label
            return

        self.recent.append(correct)
        super().observe(state, label)
        self._recall()
        if len(self.recent) == self.recent.maxlen and sum(self.recent) >= 14:
            self.trusted = True


class CalibratedMemory(AdaptiveMemory):
    """Estimate how long a temporary disagreement can last from past recoveries."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.recoveries = deque(maxlen=self.recent.maxlen)
        self.probe = None

    def evidence_needed(self):
        return max(3, 1 + max(self.recoveries, default=0))

    def observe(self, state, label):
        # Follow the old prediction even after the foreground map changes.
        # Two successive matches suggest that a discrepancy was temporary.
        if self.probe is None and self.trusted:
            prediction = self.predict(state)
            if prediction is not None and prediction != label:
                self.probe = (self.selected, self.table.copy(), 0, 0)
        if self.probe is not None:
            parts, table, misses, hits = self.probe
            key = tuple(self.parts[p](state) for p in parts)
            if key in table and table[key] == label:
                hits += 1
            else:
                misses += 1
                hits = 0
            if hits >= 2:
                self.recoveries.append(misses)
                self.probe = None
            elif misses >= self.recent.maxlen:
                self.recoveries.append(0)
                self.probe = None
            else:
                self.probe = (parts, table, misses, hits)
        super().observe(state, label)
