"""Reuse a frozen visual outcome estimate in an online cue-conditioned choice."""
from collections import Counter, defaultdict
from itertools import combinations
from math import exp, sqrt
from .grounded_outcome import row_signals


class PairRewards:
    """Simple control that estimates a reward probability for each seen pair."""
    def __init__(self):
        self.totals = defaultdict(Counter)

    def learn(self, signals, reward):
        for pair in combinations(sorted(signals), 2):
            self.totals[pair][reward] += 1

    def predict(self, signals):
        estimates = []
        for pair in combinations(sorted(signals), 2):
            counts = self.totals.get(pair)
            if counts:
                p = (counts[1]+1)/(sum(counts.values())+2)
                estimates.append((abs(p-.5), p))
        return max(estimates, default=(0, .5))[1]


class CueChoice:
    def __init__(self, visual_bank, source=None, mask=False):
        self.bank = visual_bank
        self.source = source
        self.mask = mask
        self.weights = Counter()

    def encode(self, image):
        signals = row_signals(self.bank, image)
        strength, model = 0., None
        if isinstance(self.source, PairRewards):
            strength = 2*self.source.predict(signals)-1
        elif self.source is not None:
            p, model, _ = self.source.predict(signals, self.source.definitions if self.mask else ())
            strength = 2*p-1
        return tuple(combinations(sorted(signals), 2)), strength, model

    def value(self, cue, encoded, *, lesion=False):
        pairs, signal, _ = encoded
        # Direct pair features let all arms acquire the task from target rewards.
        score = sum(self.weights[cue,pair] for pair in pairs)/sqrt(max(1, len(pairs)))
        if not lesion:
            score += self.weights[cue,'source'] * signal
        return score

    def choose(self, cue, objects, *, lesion=False):
        return int(self.value(cue, objects[1], lesion=lesion) > self.value(cue, objects[0], lesion=lesion))

    def reinforce(self, cue, chosen, reward):
        logit = self.value(cue, chosen)
        error = reward - 1/(1+exp(-max(-30., min(30., logit))))
        self.update(cue, chosen, error)

    def update(self, cue, chosen, error):
        pairs, signal, _ = chosen
        for pair in pairs:
            self.weights[cue,pair] += error / sqrt(max(1, len(pairs)))
        self.weights[cue,'source'] += error * signal


class AdaptiveCueChoice(CueChoice):
    """Compare reuse and direct learning on the rewards arriving during a task."""
    def __init__(self, visual_bank, source):
        super().__init__(visual_bank, source)
        self.direct = CueChoice(visual_bank)
        self.loss_advantage = 0.

    def value(self, cue, encoded, *, lesion=False):
        if self.loss_advantage < 0:
            return self.direct.value(cue, encoded, lesion=True)
        return super().value(cue, encoded, lesion=lesion)

    def reinforce(self, cue, chosen, reward):
        pairs, signal, model = chosen
        independent = (pairs, 0., None)
        informed_value = super().value(cue, chosen)
        direct_value = self.direct.value(cue, independent)
        informed_error = reward - 1/(1+exp(-max(-30.,min(30.,informed_value))))
        direct_error = reward - 1/(1+exp(-max(-30.,min(30.,direct_value))))
        self.loss_advantage += direct_error**2 - informed_error**2
        # Both predictors continue learning even while only one controls choices.
        self.update(cue, chosen, informed_error)
        self.direct.update(cue, independent, direct_error)
