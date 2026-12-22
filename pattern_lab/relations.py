"""Typed arithmetic for experimental relation discovery."""
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class Value:
    kind: str
    unit: str
    frame: str
    data: object
    error_bound: float = 0.0
    reason: str | None = None


def apply(op, *args):
    def unknown(reason):
        return Value('unknown', '', '', None, reason=reason)
    if op not in ('add', 'subtract', 'abs', 'same', 'multiply', 'divide'):
        return unknown('unknown operation')
    if len(args) != (1 if op == 'abs' else 2):
        return unknown('wrong arity')
    if any(a.reason or a.data is None for a in args):
        return unknown('missing input')
    if op == 'same':
        if args[0].kind != args[1].kind or args[0].unit != args[1].unit or args[0].frame != args[1].frame:
            return unknown('incompatible types')
        return Value('boolean', '', '', args[0].data == args[1].data)
    if any(a.kind not in ('scalar', 'count') or type(a.data) not in (int, float)
           or not math.isfinite(a.data) or not math.isfinite(a.error_bound)
           or a.error_bound < 0 for a in args):
        return unknown('invalid numeric input')
    if op in ('multiply', 'divide'):
        a, b = args
        if a.frame != b.frame:
            return unknown('incompatible frames')
        # Unit names are opaque. Only simplify units when the result is known.
        if op == 'multiply':
            if a.unit and b.unit:
                return unknown('compound units unsupported')
            unit = a.unit or b.unit
        else:
            if b.unit and a.unit != b.unit:
                return unknown('compound units unsupported')
            unit = '' if b.unit else a.unit
            if abs(b.data) <= b.error_bound:
                return unknown('denominator interval includes zero')
        try:
            if op == 'multiply':
                result = a.data * b.data
                error = (abs(a.data) * b.error_bound + abs(b.data) * a.error_bound
                         + a.error_bound * b.error_bound)
            else:
                result = a.data / b.data
                error = (a.error_bound + abs(result) * b.error_bound) / (abs(b.data) - b.error_bound)
                if error:
                    error = math.nextafter(error, math.inf)
            if math.isfinite(result) and math.isfinite(error):
                return Value('scalar', unit, a.frame, result, error)
        except OverflowError:
            pass
        return unknown('overflow')
    if len(args) == 2 and (args[0].unit, args[0].frame) != (args[1].unit, args[1].frame):
        return unknown('incompatible units or frames')
    try:
        result = abs(args[0].data) if op == 'abs' else (
            args[0].data + args[1].data if op == 'add' else args[0].data - args[1].data)
        error = sum(a.error_bound for a in args)
        if not math.isfinite(result) or not math.isfinite(error):
            return unknown('overflow')
    except OverflowError:
        return unknown('overflow')
    return Value('scalar', args[0].unit, args[0].frame, result, error)


class RelationDiscovery:
    """Compare candidate forecasts with the previous observed target as baseline."""

    def __init__(self, minimum=16):
        self.minimum = minimum
        self.loss = {op: 0 for op in ('add', 'subtract')}
        self.baseline_loss = 0
        self.count = 0
        self.last = None
        self.selected = None

    def predict(self, a, b):
        return apply(self.selected, a, b) if self.selected else Value('unknown', '', '', None, reason='unconfirmed')

    def observe(self, a, b, target):
        forecasts = {op: apply(op, a, b) for op in self.loss}
        if target.kind not in ('scalar', 'count') or target.reason or type(target.data) not in (int, float) or not math.isfinite(target.data):
            return
        if any(v.reason or (v.unit, v.frame) != (target.unit, target.frame) for v in forecasts.values()):
            return
        if self.last is not None:
            for op, value in forecasts.items():
                self.loss[op] += value.data != target.data
            self.baseline_loss += self.last != target.data
            self.count += 1
            best = min(self.loss, key=self.loss.get)
            if self.count >= self.minimum and self.loss[best] + 2 < self.baseline_loss:
                self.selected = best
        self.last = target.data


class DelayedDiscovery:
    """Learn from forecasts captured before independently arriving targets."""

    def __init__(self, minimum=16, limit=128):
        if minimum < 1 or limit < 1:
            raise ValueError('limits must be positive')
        self.learner = RelationDiscovery(minimum)
        self.limit = limit
        self.pending = {}
        self.receipts = {}

    def issue(self, key, a, b):
        if not isinstance(key, str) or not key:
            raise ValueError('forecast ID required')
        record = (a, b, self.learner.predict(a, b),
                  {op: apply(op, a, b) for op in self.learner.loss},
                  self.learner.last)
        if key in self.receipts:
            raise ValueError('forecast already resolved')
        if key in self.pending:
            old = self.pending[key]
            if (a, b) != old[:2]:
                raise ValueError('conflicting forecast')
            return old[2]
        if len(self.pending) + len(self.receipts) >= self.limit:
            raise ValueError('receipt capacity reached')
        self.pending[key] = record
        return record[2]

    def resolve(self, key, target):
        if key in self.receipts:
            old_target, result = self.receipts[key]
            if old_target != target:
                raise ValueError('conflicting feedback')
            return result
        if key not in self.pending:
            raise ValueError('unknown forecast')
        a, b, prediction, forecasts, baseline = self.pending[key]
        if (not isinstance(target, Value) or target.reason or target.kind not in ('scalar', 'count')
                or type(target.data) not in (int, float) or not math.isfinite(target.data)):
            raise ValueError('invalid target')
        if any(v.reason or (v.unit, v.frame) != (target.unit, target.frame) for v in forecasts.values()):
            raise ValueError('incompatible target')
        # Capture scores at issue time even if another forecast resolved first.
        model = self.learner
        if baseline is not None:
            for op, value in forecasts.items():
                model.loss[op] += value.data != target.data
            model.baseline_loss += baseline != target.data
            model.count += 1
            best = min(model.loss, key=model.loss.get)
            if model.count >= model.minimum and model.loss[best] + 2 < model.baseline_loss:
                model.selected = best
        model.last = target.data
        correct = prediction.reason is None and prediction.data == target.data
        del self.pending[key]
        self.receipts[key] = (target, correct)
        return correct
