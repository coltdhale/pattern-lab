"""Bounded experiment in incremental multimodal representation learning."""
from dataclasses import dataclass
from collections import Counter
from itertools import combinations
import math


@dataclass
class Prototype:
    center: list[float]
    observations: int = 1

    def similarity(self, values):
        return 1 - sum(abs(a - b) for a, b in zip(self.center, values)) / len(values)

    def update(self, values):
        self.observations += 1
        rate = 1 / min(self.observations, 32)
        self.center = [a + rate * (b - a) for a, b in zip(self.center, values)]


class DevelopmentLab:
    """Learn local prototypes and recurring pairs in a fixed experimental budget.

    Modalities use separate prototype banks. All subsequent learning uses IDs.
    Evaluation can be performed without changing any learned state.
    """

    def __init__(self, prototype_limit=64, pattern_limit=128, threshold=.95):
        self.prototype_limit = prototype_limit
        self.pattern_limit = pattern_limit
        self.threshold = threshold
        self.banks = {}
        self.patterns = {}
        self.definitions = {}
        self.signatures = set()
        self.candidates = Counter()
        self.counts = Counter()
        self.joints = Counter()
        self.steps = 0

    def encode(self, modality, values, learn=True):
        values = list(values)
        if not values or len(values) > 256 or any(not math.isfinite(v) or not 0 <= v <= 1 for v in values):
            raise ValueError('expected 1–256 normalized finite values')
        if modality not in ('vision', 'text', 'audio', 'sensor'):
            raise ValueError('unsupported experimental modality')
        bank = self.banks.get(modality, [])
        if bank and len(bank[0].center) != len(values):
            raise ValueError('modality dimensions must remain fixed')
        best = max(range(len(bank)), key=lambda i: bank[i].similarity(values), default=None)
        if best is not None and bank[best].similarity(values) >= self.threshold:
            if learn:
                bank[best].update(values)
            return f'{modality}:{best}'
        if learn and len(bank) < self.prototype_limit:
            self.banks.setdefault(modality, bank).append(Prototype(values))
            return f'{modality}:{len(bank)-1}'
        return None

    def observe(self, inputs, learn=True):
        active = {self.encode(modality, values, learn) for modality, values in inputs.items()} - {None}
        return self.observe_ids(active, learn)

    def observe_ids(self, active, learn=True):
        """Evaluate simultaneous activations, including learned definitions."""
        active = set(active)
        for pair, name in self.patterns.items():
            if set(pair) <= active:
                active.add(name)
        if learn:
            self.steps += 1
            self.counts.update(active)
            for pair in combinations(sorted(active)[:64], 2):
                self.joints[pair] += 1
                signature = frozenset().union(*(self.definitions.get(node, frozenset({node})) for node in pair))
                if signature in self.signatures:
                    continue
                if pair not in self.patterns and len(self.patterns) < self.pattern_limit:
                    self.candidates[pair] += 1
                    if self.candidates[pair] >= 4 and self.joints[pair] * self.steps > 1.5 * self.counts[pair[0]] * self.counts[pair[1]]:
                        name = f'pattern:{len(self.patterns)}'
                        self.patterns[pair] = name
                        self.definitions[name] = signature
                        self.signatures.add(signature)
                        del self.candidates[pair]
            if len(self.candidates) > 512:
                self.candidates = Counter(dict(self.candidates.most_common(512)))
        return sorted(active)

    def associations(self, model_id, modality):
        scores = []
        for pair, joint in self.joints.items():
            if model_id not in pair or joint < 2:
                continue
            other = pair[1] if pair[0] == model_id else pair[0]
            if other.startswith(modality + ':'):
                lift = joint * self.steps / (self.counts[model_id] * self.counts[other])
                if lift > 1:
                    scores.append((other, lift * joint / self.counts[model_id]))
        return sorted(scores, key=lambda item: (-item[1], item[0]))

    def save(self, db, *, commit=True):
        """Save one atomic snapshot to a local, trusted SQLite database."""
        import json
        from dataclasses import asdict

        state = {
            'version': 1,
            'limits': [self.prototype_limit, self.pattern_limit, self.threshold],
            'banks': {key: [asdict(p) for p in bank] for key, bank in self.banks.items()},
            'patterns': [[list(pair), name] for pair, name in self.patterns.items()],
            'counts': dict(self.counts),
            'joints': [[list(pair), count] for pair, count in self.joints.items()],
            'candidates': [[list(pair), count] for pair, count in self.candidates.items()],
            'steps': self.steps,
        }
        from contextlib import nullcontext
        with (db if commit else nullcontext()):
            db.execute('CREATE TABLE IF NOT EXISTS development_snapshot (id INTEGER PRIMARY KEY CHECK(id=1), state TEXT NOT NULL)')
            db.execute('INSERT INTO development_snapshot VALUES (1, ?) ON CONFLICT(id) DO UPDATE SET state=excluded.state', (json.dumps(state),))

    @classmethod
    def load(cls, db):
        """Restore a snapshot produced by save, including pending evidence."""
        import json

        exists = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='development_snapshot'").fetchone()
        row = db.execute('SELECT state FROM development_snapshot WHERE id=1').fetchone() if exists else None
        if row is None:
            return cls()
        state = json.loads(row[0])
        if state['version'] != 1:
            raise ValueError('unsupported developmental snapshot version')
        lab = cls(*state['limits'])
        lab.banks = {key: [Prototype(**entry) for entry in bank] for key, bank in state['banks'].items()}
        for pair, name in state['patterns']:
            lab.patterns[tuple(pair)] = name
            signature = frozenset().union(*(lab.definitions.get(node, frozenset({node})) for node in pair))
            lab.definitions[name] = signature
            lab.signatures.add(signature)
        lab.counts.update(state['counts'])
        lab.joints.update({tuple(pair): count for pair, count in state['joints']})
        lab.candidates.update({tuple(pair): count for pair, count in state['candidates']})
        lab.steps = state['steps']
        return lab
