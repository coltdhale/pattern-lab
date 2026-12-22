"""Prospectively select an operation and its operands for an output stream."""
import math
from itertools import combinations_with_replacement, product

from .relation_graph import Definition
from .relations import Value, apply


class ExpressionSearch:
    def __init__(self, graph, ports, name, budget=1024):
        self.graph = graph
        self.name = name
        refs = [('input', p) for p in sorted(set(ports))]
        refs.extend(('model', p) for p in graph.definitions)
        count = len(refs)
        if name in graph.definitions or not count or count + count*(count+1) + 2*count**2 > budget:
            raise ValueError('invalid name or search size')
        self.loss = {('abs', (r,)): 0 for r in refs}
        self.loss.update({('add', pair): 0 for pair in combinations_with_replacement(refs, 2)})
        self.loss.update({('subtract', pair): 0 for pair in product(refs, repeat=2)})
        self.loss.update({('multiply', pair): 0 for pair in combinations_with_replacement(refs, 2)})
        self.loss.update({('divide', pair): 0 for pair in product(refs, repeat=2)})
        self.refs = refs
        self.candidate = None
        self.pending = None
        self.last = None
        self.seen = self.checks = self.errors = self.reference_errors = 0

    def issue(self, inputs):
        if self.pending is not None:
            raise ValueError('resolve outstanding observation first')
        if self.name in self.graph.definitions:
            return self.graph.evaluate(self.name, inputs)[0]
        values = {r: inputs[r[1]] if r[0] == 'input' else self.graph.evaluate(r[1], inputs)[0]
                  for r in self.refs}
        candidates = [self.candidate] if self.candidate else self.loss
        self.pending = {key: apply(key[0], *(values[r] for r in key[1])) for key in candidates}
        return Value('unknown', '', '', None, reason='unconfirmed')

    def accepts_candidate(self):
        return self.errors <= 3 and self.reference_errors - self.errors >= 2

    def resolve(self, target):
        if self.pending is None:
            raise ValueError('no outstanding observation')
        def misses(v):
            return v.reason is not None or (v.unit, v.frame, v.data) != (target.unit, target.frame, target.data)
        if (target.kind not in ('scalar', 'count') or target.reason or type(target.data) not in (int, float)
                or not math.isfinite(target.data)):
            raise ValueError('invalid numeric outcome')
        if self.candidate is None:
            for key, value in self.pending.items():
                self.loss[key] += misses(value)
            self.seen += 1
            if self.seen >= 8:
                best_loss = min(self.loss.values())
                winners = [key for key, loss in self.loss.items() if loss == best_loss]
                if len(winners) == 1:
                    self.candidate = winners[0]
        else:
            self.checks += 1
            self.errors += misses(self.pending[self.candidate])
            self.reference_errors += misses(self.last)
            if self.checks == 32:
                if self.accepts_candidate():
                    op, args = self.candidate
                    self.graph.add(Definition(self.name, op, args))
                else:
                    self.loss = dict.fromkeys(self.loss, 0)
                    self.candidate = None
                    self.seen = self.checks = self.errors = self.reference_errors = 0
        self.last = target
        self.pending = None


class ProspectiveSearch(ExpressionSearch):
    """Let a unique candidate forecast during its independent validation window."""

    def tentative(self, inputs):
        if self.candidate is None:
            return Value('unknown', '', '', None, reason='no tentative relation')
        op, refs = self.candidate
        operands = [inputs[name] if source == 'input' else self.graph.evaluate(name, inputs)[0]
                    for source, name in refs]
        return apply(op, *operands)

    def accepts_candidate(self):
        # A larger search space demands a larger net advantage on later labels.
        margin = math.ceil(math.log2(len(self.loss)))
        return min(self.checks - 2 * self.errors,
                   self.reference_errors - self.errors) > margin


class EquationSearch:
    """Discover a sum constraint among named scalar streams without a target port."""

    def __init__(self, ports, budget=128):
        from itertools import combinations
        self.ports = tuple(sorted(set(ports)))
        n = len(self.ports)
        if n < 3 or n*(n-1)*(n-2)//2 > budget:
            raise ValueError('invalid port count or search size')
        self.loss = {(a,b,c): 0 for a,b in combinations(self.ports, 2)
                     for c in self.ports if c not in (a,b)}
        self.count = 0
        self.candidate = None
        self.equation = None
        self.pending = None
        self.checked = self.errors = 0
        self.mask_counts = {}

    def observe(self, values):
        if self.equation or self.candidate:
            raise ValueError('discovery already finished')
        for (a,b,c) in self.loss:
            prediction = apply('add', values[a], values[b])
            target = values[c]
            self.loss[a,b,c] += prediction.reason is not None or target.reason is not None or (
                prediction.data, prediction.unit, prediction.frame) != (target.data, target.unit, target.frame)
        self.count += 1
        best = min(self.loss.values())
        winners = [key for key in self.loss if self.loss[key] == best]
        if self.count >= 8 and len(winners) == 1 and best == 0:
            self.candidate = winners[0]

    def predict(self, missing, visible):
        if missing in visible:
            raise ValueError('hidden port must be excluded')
        return self._estimate(self.equation, missing, visible)

    @staticmethod
    def _estimate(eq, missing, visible):
        if not eq or missing not in eq:
            return Value('unknown', '', '', None, reason='no applicable equation')
        a,b,c = eq
        op, left, right = ('add', a, b) if missing == c else ('subtract', c, b if missing == a else a)
        return apply(op, visible[left], visible[right])

    def issue_check(self, missing, visible):
        if not self.candidate or self.equation or self.pending is not None or missing not in self.candidate:
            raise ValueError('invalid confirmation opportunity')
        if missing in visible:
            raise ValueError('hidden port must be excluded')
        self.pending = missing, self._estimate(self.candidate, missing, visible)

    def resolve(self, target):
        if not self.pending:
            raise ValueError('no pending check')
        missing, predicted = self.pending
        self.mask_counts[missing] = self.mask_counts.get(missing, 0) + 1
        self.errors += predicted.reason is not None or target.reason is not None or (
            predicted.data, predicted.unit, predicted.frame) != (target.data, target.unit, target.frame)
        self.checked += 1
        self.pending = None
        if self.checked >= 32 and len(self.mask_counts) == 3:
            if self.errors == 0:
                self.equation = self.candidate
            else:
                self.loss = dict.fromkeys(self.loss, 0)
                self.count = self.checked = self.errors = 0
                self.mask_counts.clear()
            self.candidate = None
