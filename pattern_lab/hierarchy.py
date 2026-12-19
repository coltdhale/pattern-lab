"""Bounded online discovery of unordered conjunctions for binary prediction.

Definitions retain their actual two inputs for execution and ablation. The
union of their primitive IDs identifies equivalent proposals across trees.
"""
from collections import Counter, deque
from dataclasses import dataclass, field
from itertools import combinations
import math
import random

Symbol = str | int


def learned_id(symbol):
    return isinstance(symbol, str) and symbol.startswith('C') and symbol[1:].isdigit()


def probability(counts):
    return (counts[1] + 1) / (counts[0] + counts[1] + 2)


@dataclass
class Candidate:
    parts: tuple[Symbol, Symbol]
    leaves: frozenset[Symbol]
    admitted: int
    last_seen: int
    outcomes: Counter = field(default_factory=Counter)
    gain: float = 0.0
    confirmation: int = 0
    confirmation_gain: float = 0.0
    name: str | None = None

    @property
    def support(self):
        return self.outcomes[0] + self.outcomes[1]

    def rank(self):
        # Prefer a confirmed refinement, then the more certain and better
        # supported of equally specific detectors. Never use creation order.
        return (len(self.leaves), abs(probability(self.outcomes) - .5),
                self.support, repr(self.parts))


class Hierarchy:
    def __init__(self, minimum=40, gain=4.0, limit=128, *, stale_after=None,
                 proposal_budget=128, seed=0):
        if minimum < 1 or limit < 1 or proposal_budget < 1:
            raise ValueError("minimum, limit and proposal_budget must be positive")
        self.stale_after = 32 * minimum if stale_after is None else stale_after
        if self.stale_after < 1:
            raise ValueError("stale_after must be positive")
        self.minimum = minimum
        self.gain = gain
        self.limit = limit
        self.proposal_budget = proposal_budget
        self.rng = random.Random(seed)
        self.baseline = Counter()
        self.step = 0
        self.next_id = 1
        self.stats = Counter()
        # One record per semantic definition, including promoted models.
        self.candidates: dict[frozenset[Symbol], Candidate] = {}
        self.definitions: dict[str, tuple[Symbol, Symbol]] = {}
        self._models: dict[str, Candidate] = {}
        self._recent = deque(maxlen=min(16, self.stale_after))

    def activate(self, symbols, disabled=frozenset()):
        present = set(symbols)
        if any(learned_id(s) for s in present):
            raise ValueError("C followed by digits is reserved for learned IDs")
        active = sorted(present, key=repr)
        fired = []
        for name, (a, b) in self.definitions.items():
            if name not in disabled and a in present and b in present:
                present.add(name)
                fired.append(name)
        return active + fired, fired

    def predict(self, symbols, disabled=frozenset()):
        _, fired = self.activate(symbols, disabled)
        if not fired:
            return probability(self.baseline), None, fired
        best = max((self._models[name] for name in fired), key=Candidate.rank)
        return probability(best.outcomes), best.name, fired

    def _pairs(self, active, present):
        # Find repeated activations *before* sampling pairs. Sampling twice
        # independently would almost never revisit a pair in a wide frame.
        groups = dict.fromkeys(old & present for old in self._recent)
        sample_size = min(len(active), 2 * self.proposal_budget)
        sample = active if len(active) == sample_size else self.rng.sample(active, sample_size)
        self._recent.append(frozenset(sample))
        groups = [sorted(g, key=repr) for g in groups if len(g) >= 2]
        if sum(len(g) * (len(g) - 1) // 2 for g in groups) <= self.proposal_budget:
            for group in groups:
                yield from combinations(group, 2)
            return
        self.stats['sampled_steps'] += 1
        for _ in range(self.proposal_budget):
            yield sorted(self.rng.sample(self.rng.choice(groups), 2), key=repr)

    def _leaves(self, symbol):
        return self._models[symbol].leaves if symbol in self._models else frozenset([symbol])

    def _propose(self, active, present):
        proposals = {}
        for a, b in self._pairs(active, present):
            left, right = self._leaves(a), self._leaves(b)
            if not left.isdisjoint(right):
                self.stats['overlap_skips'] += 1
                continue
            key = left | right
            if key in self.candidates or key in proposals:
                continue
            proposals[key] = (a, b)
        return proposals

    def _update(self, rec, outcome, reference):
        # Both probabilities are from before the current outcome.
        p = probability(rec.outcomes)
        delta = math.log2(p / reference if outcome else (1-p) / (1-reference))
        rec.gain = self._value(rec) + delta
        rec.last_seen = self.step
        rec.outcomes[outcome] += 1
        if rec.name is not None:
            return False
        if rec.confirmation:
            rec.confirmation_gain += delta
            rec.confirmation -= 1
            if not rec.confirmation:
                if rec.confirmation_gain > 0 and rec.gain >= self.gain:
                    return True
                # Old gains should not protect a trial that failed to repeat.
                rec.gain = min(rec.gain, rec.confirmation_gain)
            return False
        if rec.support >= self.minimum and rec.gain >= self.gain:
            # Validate on later occurrences before allowing children.
            rec.confirmation = max(1, self.minimum // 2)
            rec.confirmation_gain = 0.0
        return False

    def _value(self, rec):
        return rec.gain * 2 ** (-4 * (self.step - rec.last_seen) / self.stale_after)

    def _drop(self, rec, reason):
        del self.candidates[rec.leaves]
        if rec.name:
            del self.definitions[rec.name]
            del self._models[rec.name]
            self.stats['retired'] += 1
        self.stats[reason] += 1

    def _maintain(self, proposals):
        # Pin dependencies of both trials and promoted models.
        pinned = {s for rec in self.candidates.values() for s in rec.parts}
        victims = []
        for rec in list(self.candidates.values()):
            if rec.name and rec.name in pinned:
                continue
            if self.step - rec.last_seen >= self.stale_after:
                self._drop(rec, 'expired')
            elif rec.support >= self.minimum and rec.gain < -self.gain:
                self._drop(rec, 'unhelpful')
            elif (proposals and self.step - rec.admitted >= self._recent.maxlen
                  and self._value(rec) <= self.gain / 2):
                victims.append(rec)

        # Spread admissions over many observations, even when starting empty.
        admissions = max(1, self.limit // 16)
        if min(len(proposals), admissions) > self.limit - len(self.candidates):
            victims.sort(key=lambda rec: (self._value(rec), rec.support, rec.last_seen),
                         reverse=True)
        for key, parts in proposals.items():
            if not admissions:
                self.stats['admission_skips'] += 1
                continue
            if any(learned_id(s) and s not in self._models for s in parts):
                continue
            if len(self.candidates) == self.limit:
                # Earlier admissions in this same step may now rely on a leaf.
                while victims and victims[-1].name in pinned:
                    victims.pop()
                if not victims:
                    self.stats['capacity_skips'] += 1
                    continue
                victim = victims.pop()
                if victim.name in parts:
                    self.stats['capacity_skips'] += 1
                    continue
                self._drop(victim, 'replaced')
            self.candidates[key] = Candidate(parts, key, self.step, self.step)
            pinned.update(parts)
            admissions -= 1
        self.stats['peak_records'] = max(self.stats['peak_records'], len(self.candidates))

    def learn(self, symbols, outcome):
        if outcome not in (0, 1):
            raise ValueError("expected a binary outcome")
        active, fired = self.activate(symbols)
        self.step += 1
        present = set(active)
        proposals = self._propose(active, present)
        # A sampled proposal budget must never skip scoring existing records.
        # Freeze simpler forecasts so a parent cannot see its child's update.
        simpler = sorted((self._models[s] for s in fired), key=Candidate.rank, reverse=True)
        forecasts = [(r.leaves, probability(r.outcomes)) for r in simpler]
        base = probability(self.baseline)
        live = forecasts[0][1] if forecasts else base
        eligible = []
        for key, rec in self.candidates.items():
            a, b = rec.parts
            if a in present and b in present:
                # Trials must beat the current prediction. For an existing
                # rule compare against the best simpler definition it refines.
                reference = live
                if rec.name:
                    reference = next((p for subset, p in forecasts if subset < key), base)
                if self._update(rec, outcome, reference):
                    eligible.append(rec)
        if eligible:
            # Co-firing trials cannot all claim the same improvement.
            winner = max(eligible, key=lambda r: (r.confirmation_gain, r.gain, -len(r.leaves)))
            winner.name = f'C{self.next_id:04d}'
            self.next_id += 1
            self.definitions[winner.name] = winner.parts
            self._models[winner.name] = winner
            self.stats['promoted'] += 1
            # Recheck competing trials against the newly available predictor.
            for rec in self.candidates.values():
                if rec.confirmation and all(part in present for part in rec.parts):
                    rec.confirmation = 0
        self.baseline[outcome] += 1
        self._maintain(proposals)

    def snapshot(self):
        """Serialize the bounded detector graph, including pending trials."""
        return {
            'version': 1,
            'minimum': self.minimum, 'gain': self.gain, 'limit': self.limit,
            'stale_after': self.stale_after, 'proposal_budget': self.proposal_budget,
            'rng_state': self.rng.getstate(),
            'baseline': list(self.baseline.items()), 'step': self.step,
            'next_id': self.next_id, 'stats': dict(self.stats),
            'candidates': [
                {'parts': rec.parts, 'leaves': sorted(rec.leaves, key=repr),
                 'admitted': rec.admitted, 'last_seen': rec.last_seen,
                 'outcomes': list(rec.outcomes.items()), 'gain': rec.gain,
                 'confirmation': rec.confirmation, 'confirmation_gain': rec.confirmation_gain,
                 'name': rec.name}
                for rec in self.candidates.values()
            ],
            'definition_order': list(self.definitions),
            'recent': [sorted(frame, key=repr) for frame in self._recent],
        }

    @classmethod
    def restore(cls, state):
        if state['version'] != 1:
            raise ValueError('unsupported hierarchy snapshot version')
        fields = ('minimum', 'gain', 'limit', 'stale_after', 'proposal_budget')
        model = cls(**{name: state[name] for name in fields})
        version, internal, gaussian = state['rng_state']
        model.rng.setstate((version, tuple(internal), gaussian))
        model.baseline.update(dict(state['baseline']))
        model.step = state['step']
        model.next_id = state['next_id']
        model.stats.update(state['stats'])
        promoted = {}
        for data in state['candidates']:
            rec = Candidate(**{**data, 'parts': tuple(data['parts']),
                               'leaves': frozenset(data['leaves']),
                               'outcomes': Counter(dict(data['outcomes']))})
            model.candidates[rec.leaves] = rec
            if rec.name:
                promoted[rec.name] = rec
        for name in state['definition_order']:
            model._models[name] = promoted[name]
            model.definitions[name] = promoted[name].parts
        model._recent.extend(frozenset(frame) for frame in state['recent'])
        return model
