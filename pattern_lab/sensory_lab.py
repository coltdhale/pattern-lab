"""Persistent, bounded sensory experiment with ordered byte patterns."""
from collections import Counter
import json
import math

from .development import DevelopmentLab
from .observations import sensory_vectors
from .temporal import TemporalStatistics


class SensoryLab:
    def __init__(self, db):
        self.db = db
        db.execute('CREATE TABLE IF NOT EXISTS sensory_state (id INTEGER PRIMARY KEY CHECK(id=1), data TEXT NOT NULL)')
        row = db.execute('SELECT data FROM sensory_state WHERE id=1').fetchone()
        self.lab = DevelopmentLab.load(db)
        data = json.loads(row[0]) if row else {}
        self.byte_pairs = Counter({tuple(key): n for key, n in data.get('pairs', [])})
        self.byte_rules = {tuple(key): name for key, name in data.get('rules', [])}
        self.temporal = TemporalStatistics(data.get('temporal'))
        self.elastic = False
        self.can_expand = True
        self.chunk_limit = data.get('chunk_limit', 128)
        self.temporal.max_rules = data.get('sequence_limit', self.temporal.max_rules)
        self.reuse = Counter(data.get('reuse', {}))
        self._fit_frame()
        db.commit()

    def _fit_frame(self):
        # Retain space for every simultaneously firing definition, including
        # the primitive banks, independently of proposal sampling.
        capacity = sum(self.limits().values()) + 4*self.lab.prototype_limit
        self.temporal.max_frame_ids = max(768, capacity)
        self.temporal.max_stats_ids = max(768, capacity)

    def limits(self):
        return dict(Pattern=self.lab.pattern_limit, Chunk=self.chunk_limit,
                    Sequence=self.temporal.max_rules)

    def _grow(self, active):
        self.reuse.update(name for name in active if name.startswith(('pattern:', 'chunk:', 'temporal:')))
        if self.lab.steps % 64:
            return
        uses, self.reuse = self.reuse, Counter()
        if not self.can_expand:
            return
        # A full family earns extra space from demonstrated reuse across
        # separate frames. The shared reserve bounds memory and frame cost.
        limits = self.limits()
        groups = {'Pattern': self.lab.patterns.values(), 'Chunk': self.byte_rules.values(),
                  'Sequence': self.temporal.rules.keys()}
        spare = max(0, 4096 - sum(limits.values()))
        for family, names in groups.items():
            if len(names) < limits[family]:
                continue
            reused = sum(uses[name] >= 2 for name in names)
            allowance = min(spare, math.isqrt(reused))
            limits[family] += allowance
            spare -= allowance
        self.lab.pattern_limit = limits['Pattern']
        self.chunk_limit = limits['Chunk']
        self.temporal.max_rules = limits['Sequence']
        self._fit_frame()

    def observe(self, image=None, text=None, sensors=None, stream='default', *, learn=True, disabled_temporal=(), checkpoint=True):
        vectors = list(sensory_vectors(image, text, sensors))
        # Uniformly distributed visual samples retain the observation extent.
        vision = [row for row in vectors if row[0] == 'vision']
        if len(vision) > 256:
            vision = [vision[i * len(vision) // 256] for i in range(256)]
        vectors = vision + [row for row in vectors if row[0] != 'vision']
        occurrences = []
        for channel, values, region in vectors:
            model_id = self.lab.encode(channel, values, learn)
            if model_id is not None:
                occurrences.append({'model_id': model_id, 'channel': channel, 'region': region})
        # Discover byte sequences in order, retaining repeated byte occurrences.
        # Every rule executes only after it has been learned on earlier inputs.
        sequence = [(f'byte:{value}', i, i + 1) for i, value in enumerate((text or '').encode('utf-8'))]
        for pair, name in self.byte_rules.items():
            result = []
            i = 0
            while i < len(sequence):
                if i + 1 < len(sequence) and (sequence[i][0], sequence[i + 1][0]) == pair:
                    result.append((name, sequence[i][1], sequence[i + 1][2]))
                    occurrences.append({'model_id': name, 'channel': 'text', 'region': [sequence[i][1], sequence[i + 1][2]]})
                    i += 2
                else:
                    result.append(sequence[i])
                    i += 1
            sequence = result
        if learn:
            for pair in sorted({(a[0], b[0]) for a, b in zip(sequence, sequence[1:])}):
                if pair not in self.byte_rules:
                    self.byte_pairs[pair] += 1
            if (text or not self.elastic) and len(self.byte_rules) < self.chunk_limit and self.byte_pairs:
                pair, support = min(self.byte_pairs.items(), key=lambda item: (-item[1], item[0]))
                if support >= 4:
                    self.byte_rules[pair] = f'chunk:{len(self.byte_rules)}'
                    del self.byte_pairs[pair]
            self.byte_pairs = Counter(dict(self.byte_pairs.most_common(512)))
        ids = {item['model_id'] for item in occurrences}
        simultaneous = self.lab.observe_ids(ids, learn)
        temporal = self.temporal.observe_frame(stream, simultaneous, learn=learn,
                                               disabled=disabled_temporal)
        if learn and self.elastic:
            self._grow(temporal['active'])
        if learn and checkpoint:
            with self.db:
                self.checkpoint()
        return {'occurrences': occurrences, 'active': temporal['active'], 'stream': stream,
                'temporal_matches': temporal['matches'], 'temporal_firings': temporal['firings'],
                'temporal_promoted': temporal['promoted'], 'temporal_restored': temporal['restored'],
                'temporal_retired': temporal['retired'],
                **self.status()}

    def checkpoint(self):
        """Write the current state as part of the caller's transaction."""
        self.lab.save(self.db, commit=False)
        state = {'chunk_limit': self.chunk_limit, 'sequence_limit': self.temporal.max_rules,
                 'reuse': dict(self.reuse), 'pairs': list(self.byte_pairs.items()),
                 'rules': list(self.byte_rules.items()),
                 'temporal': self.temporal.snapshot()}
        self.db.execute('INSERT INTO sensory_state VALUES (1, ?) ON CONFLICT(id) DO UPDATE SET data=excluded.data',
                        (json.dumps(state),))

    def status(self):
        return {
            'observations': self.lab.steps,
            'prototypes': sum(len(bank) for bank in self.lab.banks.values()),
            'patterns': len(self.lab.patterns),
            'chunks': len(self.byte_rules),
            'temporal_pairs': len(self.temporal.joints),
            'temporal_models': len(self.temporal.rules),
            'temporal_archived': len(self.temporal.archived),
            'temporal_comparable_pairs': len(self.temporal.context_joints),
            'temporal_trials': len(self.temporal.trials),
            'temporal_probation': len(self.temporal.probation),
            'temporal_stats': dict(self.temporal.stats),
            'recent_streams': len(self.temporal.history),
            'candidates': len(self.byte_pairs) + len(self.lab.candidates),
        }
