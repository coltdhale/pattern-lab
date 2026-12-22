"""Reuse confirmed arithmetic definitions on a stream with delayed labels."""
from collections import deque
import math

from .relation_graph import RelationGraph
from .relation_search import ExpressionSearch, ProspectiveSearch
from .relations import Value


class ContinualRelations:
    search_type = ExpressionSearch

    def __init__(self, ports, budget=1024):
        self.ports = tuple(ports)
        self.graph = RelationGraph()
        self.budget = budget
        self.active = None
        self.search = None
        self.pending = None
        self.history = deque(maxlen=5)
        self.misses = deque(maxlen=5)

    def predict(self, inputs):
        if self.active is None:
            return Value('unknown', '', '', None, reason='no active relation')
        return self.graph.evaluate(self.active, inputs)[0]

    def issue(self, inputs):
        if self.pending is not None:
            raise ValueError('resolve current forecast first')
        if self.active is None:
            if self.search is None:
                name = 'r' + str(len(self.graph.definitions) + 1)
                self.search = self.search_type(self.graph, self.ports, name, self.budget)
            self.search.issue(inputs)
        self.pending = dict(inputs)
        return self.predict(inputs)

    @staticmethod
    def matches(prediction, target):
        return (prediction.reason is None and prediction.unit == target.unit
                and prediction.frame == target.frame and prediction.data == target.data)

    def resolve(self, target):
        if self.pending is None:
            raise ValueError('no pending forecast')
        if (not isinstance(target, Value) or target.reason or target.kind not in ('scalar', 'count')
                or type(target.data) not in (float, int) or not math.isfinite(target.data)):
            raise ValueError('expected finite numeric feedback')
        inputs = self.pending
        if self.active is not None:
            self.misses.append(not self.matches(self.predict(inputs), target))
            if sum(self.misses) >= 3:
                self.active = None
                self.history.clear()
                self.misses.clear()
        else:
            self.search.resolve(target)
            self.history.append((inputs, target))
            if self.search.name in self.graph.definitions:
                self.active = self.search.name
            elif len(self.history) == self.history.maxlen:
                matching = [name for name in self.graph.definitions
                            if all(self.matches(self.graph.evaluate(name, x)[0], y) for x, y in self.history)]
                if len(matching) == 1:
                    self.active = matching[0]
            if self.active is not None:
                self.search = None
                self.history.clear()
                self.misses.clear()
        self.pending = None


class EvidenceRelations(ContinualRelations):
    """Choose a stored rule and history length by their prior forecast losses."""

    def __init__(self, ports, budget=1024, history_limit=64):
        super().__init__(ports, budget)
        if history_limit < 1:
            raise ValueError('history_limit must be positive')
        self.errors = deque(maxlen=history_limit)
        lengths = [1]
        while lengths[-1] * 2 <= history_limit:
            lengths.append(lengths[-1] * 2)
        self.horizon_loss = dict.fromkeys(lengths, 0)
        self.horizon = 1
        self.votes = dict.fromkeys(lengths)
        self.forecasts = {}

    def _choices(self):
        # Short and long views compete. Each can abstain at a loss of 1/2.
        horizons = {min(h, len(self.errors)) for h in self.horizon_loss}
        totals = {name: 0 for name in self.graph.definitions}
        choices = {}
        for length, errors in enumerate(reversed(self.errors), 1):
            for name in totals:
                totals[name] += errors.get(name, 0)
            if length in horizons:
                # A confirmed graph entry retains one correct pseudo-observation.
                winner = min(totals, key=lambda n: (totals[n], n != self.active, n), default=None)
                choices[length] = winner if winner and totals[winner] < 1 else None
        return {h: choices.get(min(h, len(self.errors))) for h in self.horizon_loss}

    def resolve(self, target):
        if self.pending is None:
            raise ValueError('no pending forecast')
        if (not isinstance(target, Value) or target.reason or target.kind not in ('scalar', 'count')
                or type(target.data) not in (int, float) or not math.isfinite(target.data)):
            raise ValueError('expected finite numeric feedback')
        # Score the choices available when this observation was issued.
        errors = {name: -1 if self.matches(pred, target) else 1
                  for name, pred in self.forecasts.items()}
        for h, name in self.votes.items():
            self.horizon_loss[h] = self.horizon_loss.get(h, 0) + errors.get(name, 0)
        self.errors.append(errors)
        promoted = None
        if self.search is not None:
            self.search.resolve(target)
            if self.search.name in self.graph.definitions:
                promoted = self.search.name
                definition = self.graph.definitions[promoted]
                for name, previous in self.graph.definitions.items():
                    if name != promoted and (definition.op, definition.arguments) == (previous.op, previous.arguments):
                        del self.graph.definitions[promoted]
                        promoted = name
                        break
                self.search = None
        choices = dict.fromkeys(self.horizon_loss, promoted) if promoted else self._choices()
        self.votes = choices
        self.horizon = min(choices, key=lambda h: (self.horizon_loss.get(h, 0), h))
        self.active = choices[self.horizon]
        self.pending = None

    def issue(self, inputs):
        prediction = super().issue(inputs)
        if self.active is not None and self.search is not None:
            self.search.issue(inputs)
        self.forecasts = {name: self.graph.evaluate(name, inputs)[0] for name in self.graph.definitions}
        return prediction


class ProvisionalRelations(EvidenceRelations):
    """Use the search leader while recall abstains, then validate it for storage."""

    search_type = ProspectiveSearch

    def predict(self, inputs):
        if self.active is None and self.search is not None and self.search.candidate is not None:
            return self.search.tentative(inputs)
        return super().predict(inputs)
