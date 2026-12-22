"""Reuse confirmed arithmetic definitions on a stream with delayed labels."""
from collections import deque
import math

from .relation_graph import RelationGraph
from .relation_search import ExpressionSearch
from .relations import Value


class ContinualRelations:
    def __init__(self, ports, budget=256):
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
                self.search = ExpressionSearch(self.graph, self.ports, name, self.budget)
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
