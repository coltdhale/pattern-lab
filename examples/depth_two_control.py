"""Fresh exact-fit search control for the clean compound arithmetic task."""
from itertools import combinations


class DepthTwoControl:
    def __init__(self, ports):
        # Every ordered expression with three distinct inputs and two signed
        # additions/subtractions has a coefficient vector in this set.
        self.candidates = []
        for triple in combinations(ports, 3):
            for neg in ((), *((p,) for p in triple), *combinations(triple, 2)):
                self.candidates.append(tuple((p, -1 if p in neg else 1) for p in triple))
        self.seen = self.confirmed = self.evaluations = 0

    def evaluate(self, expr, x):
        self.evaluations += 1
        return sum(sign * x[p].data for p, sign in expr)

    def predict(self, x):
        if len(self.candidates) == 1 and self.confirmed >= 32:
            return self.evaluate(self.candidates[0], x)
        return None

    def observe(self, x, value):
        if self.confirmed >= 32:
            return
        confirming = len(self.candidates) == 1 and self.seen >= 8
        self.candidates = [expr for expr in self.candidates if self.evaluate(expr, x) == value]
        self.seen += 1
        if confirming and self.candidates:
            self.confirmed += 1
