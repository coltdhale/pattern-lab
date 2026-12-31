"""A local rule learner and bounded UCEE advice for the resident's planner."""
from collections import Counter, deque
from math import exp, tanh
from statistics import mean

from nextlab.synthesis import execute
from objective import Frame, Offer, terms

from .rules import discover


class Memory:
    """Retain confirmed programs separately from the current working hypotheses."""

    def __init__(self, candidate, search=discover, adaptive=True, infer_failures=False):
        self.candidate = candidate
        self.search = search
        self.adaptive = adaptive
        self.infer_failures = infer_failures
        self.rejected = deque(maxlen=6)
        self.episodes = deque(maxlen=6)
        self.archive = {}
        self.hypotheses = ()
        self.changes = 0
        self.calls = 0
        self.units = 0

    def forecast(self, x, options):
        # Copying names, colors or positions cannot carry an action across tasks.
        proposals = self.hypotheses or tuple(self.archive)
        failures = [(u, v) for u, v, ok in self.episodes if not ok]
        votes = Counter()
        for word in proposals:
            self.units += len(word) * (1 + len(failures))
            if any(execute(word, u) == v for u, v in failures):
                continue
            prediction = execute(word, x)
            for action, effect in options.items():
                if effect == prediction:
                    votes[action] += 1
        hits = sum(ok for _, _, ok in self.episodes)
        support = hits if self.hypotheses else int(bool(self.archive))
        if not votes and self.rejected:
            # Rejection of an effect is only negative evidence. Under a new
            # symbol assignment it may be a different button that produces it.
            plausibility = dict.fromkeys(options, 1.)
            for explanations in self.rejected:
                projections = Counter(execute(w, x) for w in explanations)
                self.units += sum(map(len, explanations))
                for a, y in options.items():
                    plausibility[a] *= 1 - projections[y] / len(explanations)
            total = sum(plausibility.values())
            if total and max(plausibility.values()) > min(plausibility.values()):
                return {a: p/total for a, p in plausibility.items()}, .65
        confidence = support / (1 + support) if votes else 0.
        return {a: votes[a] / max(1, votes.total()) for a in options}, confidence

    def learn(self, x, chosen, ok):
        # Use only the consequence of the executed action. Never assume which
        # of the other alternatives would have worked.
        old = self.hypotheses
        survivors = tuple(w for w in old if (execute(w, x) == chosen) == ok)
        self.units += sum(map(len, old))
        if old and not survivors and self.adaptive:
            self.episodes.clear()
            self.rejected.clear()
            self.changes += 1
        self.episodes.append((x, chosen, ok))
        self.hypotheses = survivors
        positive = tuple((u, v) for u, v, good in self.episodes if good)
        if self.infer_failures and not ok and not survivors:
            # Construct competing explanations of a mistake, never a fabricated success.
            rejected, _, _, work, _ = self.search(self.candidate, ((x, chosen),), (), True)
            self.calls += 1
            self.units += work
            if rejected:
                self.rejected.append(tuple(rejected[:12]))
        if ok:
            self.rejected.clear()
        if ok and not survivors:
            # Search from observed successes only. The newest pair can validate
            # earlier examples, but these are all learning data.
            split = max(1, len(positive)-1)
            ranked, _, _, work, _ = self.search(self.candidate, positive[:split], positive[split:], True)
            self.calls += 1
            self.units += work
            negatives = [(u, v) for u, v, good in self.episodes if not good]
            self.hypotheses = tuple(w for w in ranked[:12]
                                    if all(execute(w, u) != v for u, v in negatives))
            self.units += sum(map(len, ranked[:12])) * len(negatives)
        # Require recurrence on distinct inputs before retaining a skill.
        if len({u for u, _ in positive}) >= 2:
            for word in self.hypotheses:
                self.archive.pop(word, None)
                self.archive[word] = True
                if len(self.archive) > 24:
                    self.archive.pop(next(iter(self.archive)))


class Adviser:
    """Translate local predictions into the same 13 quantities as the frozen formula."""

    def __init__(self, candidate, mode):
        if mode not in ('native', 'equation', 'rules', 'hybrid', 'fixed', 'shadow', 'exclude', 'adaptive', 'plain'):
            raise ValueError('Unknown comparison')
        self.mode = mode
        self.candidate = candidate
        self.memory = Memory(None if mode == 'plain' else candidate, adaptive=mode != 'fixed',
                             infer_failures=mode in ('exclude', 'adaptive', 'plain'))
        self.log_odds = 0.
        self.predictions = {}
        self.pending = None
        self.trace = None

    def prepare(self, x, options):
        if self.pending is not None:
            raise RuntimeError('Outcome still pending')
        if not 1 <= len(options) <= 32 or not 1 <= len(x) <= 32 or any(
            len(y) != len(x) or any(type(v) is not int or not 0 <= v < 11 for v in x+y)
            for y in options.values()
        ):
            raise ValueError('Invalid observable alternatives')
        self.trace = None
        self.pending = x, dict(options)

    def adjust(self, scores, budget):
        x, options = self.pending
        if set(options) != set(scores):
            raise ValueError('Action menu changed')
        if self.mode == 'native':
            return
        vote, confidence = ({a: 0. for a in options}, 0.)
        if self.mode != 'equation':
            vote, confidence = self.memory.forecast(x, options)
        # Planning resources here are the resident's local compute allocation.
        # Never invent a body energy estimate. Keep proof-search work separately.
        frame = Frame(budget, budget, frozenset(options))
        penalties = {}
        errors = {}
        costs = {}
        weight = 1 / (1 + exp(-self.log_odds)) if self.mode == 'adaptive' else float(
            self.mode not in ('rules', 'exclude', 'plain'))
        for action, row in scores.items():
            prior = .5 + .5 * tanh(row['value'])
            p = (1-confidence) * prior + confidence * vote[action]
            matched = confidence * vote[action]
            n = len(self.memory.episodes)
            error = row['prior_error']
            uncertainty = 4*p*(1-p)
            offer = Offer(action, 1, error=.5 if error is None else min(1., abs(error)/2),
                          belief=p, loss=1-p, samples=n, mismatch=confidence*abs(vote[action]-prior),
                          info=uncertainty, novelty=1/(1+row['state_visits']),
                          reuse=matched, bits=4*min((len(w) for w in self.memory.hypotheses), default=0))
            # No measured cosine is available for these choices.
            vector = terms(offer, frame, min(budget-1, len(scores)), True, 7) + (0., 0.)
            errors[action] = 1-p
            costs[action] = self.candidate.score(vector) if weight else 0.
            penalties[action] = (1-weight)*errors[action] + weight*costs[action]
        if self.mode == 'adaptive':
            # Two prospective forecasts over mutually exclusive actions. Only the
            # selected action's outcome is observed. Unchosen outcomes stay unknown.
            def forecast(values):
                weights = {a: exp(-3 * v) for a, v in values.items()}
                return {a: w / sum(weights.values()) for a, w in weights.items()}
            local, joint = forecast(errors), forecast(costs)
            self.predictions = {a: (local[a], joint[a]) for a in scores}
        center = mean(penalties.values())
        scale = .2 + 1.6 * confidence
        self.trace = {}
        for action, row in scores.items():
            delta = scale * tanh(3 * (center - penalties[action]))
            self.trace[action] = dict(native=row['score'], cost=penalties[action], vote=vote[action],
                                      confidence=confidence, delta=delta, weight=weight)
            if self.mode != 'shadow':
                row['score'] += delta

    def observe(self, action, success):
        if self.pending is None or type(success) is not bool:
            raise ValueError('Expected one observed outcome')
        x, options = self.pending
        if action not in options:
            raise ValueError('Action was not offered')
        if self.mode == 'adaptive':
            local, joint = self.predictions[action]
            relative = (local - success)**2 - (joint - success)**2
            self.log_odds = max(-5., min(5., .9*self.log_odds + 2*relative))
            self.predictions.clear()
        if self.mode not in ('native', 'equation'):
            self.memory.learn(x, options[action], success)
        self.pending = None
