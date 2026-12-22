"""Bounded, replayable expressions and delayed prediction feedback."""
from dataclasses import dataclass

from .relations import Value, apply


@dataclass(frozen=True)
class Definition:
    name: str
    op: str
    arguments: tuple


class RelationGraph:
    def __init__(self, limit=128, pending_limit=128, receipt_limit=4096):
        if limit < 1 or pending_limit < 1 or receipt_limit < 1:
            raise ValueError('limits must be positive')
        self.limit = limit
        self.pending_limit = pending_limit
        self.receipt_limit = receipt_limit
        self.definitions = {}
        self.pending = {}
        self.resolved = {}

    def add(self, definition):
        if definition.name in self.definitions or len(self.definitions) >= self.limit:
            raise ValueError('duplicate definition or capacity reached')
        arities = {'add': 2, 'subtract': 2, 'abs': 1, 'same': 2, 'multiply': 2, 'divide': 2}
        if definition.op not in arities or len(definition.arguments) != arities[definition.op]:
            raise ValueError('invalid operation or arity')
        for kind, name in definition.arguments:
            if kind not in ('input', 'model') or not isinstance(name, str) or not name:
                raise ValueError('invalid argument')
            if kind == 'model' and name not in self.definitions:
                raise ValueError('dependency must already exist')
        self.definitions[definition.name] = definition

    def status(self):
        depths = {}
        dependencies = 0
        for name, definition in self.definitions.items():
            parents = [ref for kind, ref in definition.arguments if kind == 'model']
            depths[name] = 1 + max((depths[parent] for parent in parents), default=0)
            dependencies += len(parents)
        return dict(definitions=len(depths), dependencies=dependencies,
                    max_depth=max(depths.values(), default=0), limit=self.limit)

    def evaluate(self, name, inputs, disabled=()):
        disabled = set(disabled)
        cache = {}
        trace = []

        def visit(model):
            if model in cache:
                return cache[model]
            if model in disabled:
                return Value('unknown', '', '', None, reason='disabled')
            definition = self.definitions[model]
            values = tuple(inputs.get(ref, Value('unknown', '', '', None, reason='missing input'))
                           if kind == 'input' else visit(ref)
                           for kind, ref in definition.arguments)
            value = apply(definition.op, *values)
            cache[model] = value
            trace.append((model, value))
            return value

        result = visit(name)
        return result, trace

    def issue(self, forecast_id, model, inputs):
        if not isinstance(forecast_id, str) or not forecast_id:
            raise ValueError('forecast ID required')
        if forecast_id in self.resolved:
            raise ValueError('forecast already resolved')
        if forecast_id not in self.pending and len(self.resolved) + len(self.pending) >= self.receipt_limit:
            raise ValueError('receipt capacity reached')
        result, trace = self.evaluate(model, inputs)
        record = (model, tuple(sorted(inputs.items())), result, tuple(trace))
        if forecast_id in self.pending:
            if self.pending[forecast_id] != record:
                raise ValueError('conflicting forecast retry')
            return result
        if len(self.pending) >= self.pending_limit:
            raise ValueError('forecast capacity reached')
        self.pending[forecast_id] = record
        return result

    def resolve(self, forecast_id, target):
        if forecast_id in self.resolved:
            old_target, correct = self.resolved[forecast_id]
            if old_target != target:
                raise ValueError('conflicting feedback')
            return correct
        if forecast_id not in self.pending:
            raise ValueError('unknown forecast')
        predicted = self.pending[forecast_id][2]
        if not isinstance(target, Value) or target.reason or target.data is None:
            raise ValueError('target must be observed')
        if predicted.reason:
            correct = False
        elif (predicted.kind, predicted.unit, predicted.frame) != (target.kind, target.unit, target.frame):
            raise ValueError('incompatible target')
        else:
            correct = predicted.data == target.data
        del self.pending[forecast_id]
        self.resolved[forecast_id] = (target, correct)
        return correct


class ContextualReadout:
    """Score retained definitions against observed outcomes for each input context."""

    def __init__(self, graph):
        self.graph = graph
        self.scores = {}

    def select(self, context):
        scores = self.scores.get(context, {})
        best = max(scores.values(), default=0)
        winners = [name for name in scores if scores[name] == best]
        if best > 0 and len(winners) == 1:
            return winners[0]
        return None

    def predict(self, context, inputs, disabled=()):
        winner = self.select(context)
        if winner is None:
            return Value('unknown', '', '', None, reason='no established readout')
        return self.graph.evaluate(winner, inputs, disabled)[0]

    def observe(self, context, inputs, target):
        if target.reason or target.data is None:
            raise ValueError('target must be observed')
        scores = self.scores.setdefault(context, {})
        for name in self.graph.definitions:
            pred = self.graph.evaluate(name, inputs)[0]
            matched = (pred.reason is None and
                       (pred.kind, pred.unit, pred.frame, pred.data) ==
                       (target.kind, target.unit, target.frame, target.data))
            scores[name] = scores.get(name, 0) + (1 if matched else -1)
