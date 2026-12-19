"""Bounded temporal association statistics and reusable delayed detectors.

Time is measured in observations within one stream. A detector can reference
a firing from a preceding observation and a firing in the present observation.
Definitions form a DAG, even when their occurrences span several observations.
"""
from collections import Counter, OrderedDict, deque
from dataclasses import asdict, dataclass
import random
import heapq


@dataclass
class Confirmation:
    admitted: int
    baseline: float
    opportunities: int = 0
    hits: int = 0


@dataclass
class TemporalRule:
    before: str
    after: str
    lag: int
    created_at: int
    last_seen: int
    confidence: float
    baseline: float
    hits: int = 0

    @property
    def key(self):
        return self.lag, self.before, self.after


class TemporalStatistics:
    max_lag = 3
    max_streams = 32
    max_features = 24
    max_frame_ids = 768
    max_stats_ids = 768
    max_pairs = 4096
    max_probation = 512
    proposal_budget = 64
    admission_budget = 12
    admission_support = 2
    max_rules = 128
    max_archive = 128
    max_trials = 64
    max_span = 12
    max_leaves = 16
    confirmation_opportunities = 4
    trial_lifetime = 128
    stale_after = 512
    decay_interval = 256

    def __init__(self, state=None):
        state = state or {}
        self.history = OrderedDict(
            (stream, deque((tuple(ids) for ids in frames), maxlen=self.max_lag))
            for stream, frames in state.get('history', [])
        )
        # Older checkpoints contain only sampled history. New checkpoints also
        # retain the complete bounded frames for executing already learned rules.
        self.rule_history = OrderedDict(
            (stream, deque((frozenset(ids) for ids in frames), maxlen=self.max_lag))
            for stream, frames in state.get('rule_history', state.get('history', []))
        )
        self.opportunities = Counter(dict(state.get('opportunities', [])))
        self.before = Counter({tuple(key): n for key, n in state.get('before', [])})
        self.after = Counter({tuple(key): n for key, n in state.get('after', [])})
        self.joints = Counter({tuple(key): n for key, n in state.get('joints', [])})
        self.context_opportunities = Counter({tuple(key): n for key, n in state.get('context_opportunities', [])})
        self.context_before = Counter({tuple(key): n for key, n in state.get('context_before', [])})
        self.context_after = Counter({tuple(key): n for key, n in state.get('context_after', [])})
        self.context_joints = Counter({tuple(key): n for key, n in state.get('context_joints', [])})
        self.probation = OrderedDict((tuple(key), count) for key, count in state.get('probation', []))
        self.known_ids = set(state.get('known_ids', []))
        self.known_ids.update(name for _, name in self.before)
        self.known_ids.update(name for _, name in self.after)
        for frames in self.history.values():
            for frame in frames:
                self.known_ids.update(frame)
        self.steps = state.get('steps', self.opportunities[1])
        self.rules = {name: TemporalRule(**data) for name, data in state.get('rules', [])}
        self.archived = OrderedDict(state.get('archived', []))
        self.next_id = state.get('next_id', 1)
        # Confirmation trials from the original generic opportunity counts
        # need fresh comparable-frame evidence. Retain the original counters.
        self.trials = {tuple(key): Confirmation(**data) for key, data in state.get('trials', [])
                       if 'context_opportunities' in state}
        self.stats = Counter(state.get('stats', {}))
        self.signatures = {}
        for name, rule in self.rules.items():
            self.signatures[name] = self.signature(rule.key)

    def signature(self, key):
        lag, left, right = key
        left_leaves = self.signatures.get(left, frozenset({(0, left)}))
        right_leaves = self.signatures.get(right, frozenset({(0, right)}))
        return frozenset((offset - lag, model_id) for offset, model_id in left_leaves) | right_leaves

    def activate(self, stream, ids, disabled=()):
        """Execute existing detectors without changing statistics or history."""
        active = set(ids)
        if len(active) > self.max_frame_ids - self.max_rules:
            raise ValueError('too many primitive activations in temporal frame')
        if any(name.startswith('temporal:') for name in active):
            raise ValueError('temporal IDs are reserved for learned detectors')
        inactive = set(disabled)
        frames = self.rule_history.get(stream, ())
        firings = []
        for name, rule in self.rules.items():
            if name in inactive or rule.before in inactive or rule.after in inactive:
                inactive.add(name)
                continue
            if (len(frames) >= rule.lag and rule.before in frames[-rule.lag]
                    and rule.after in active):
                active.add(name)
                firings.append({'model_id': name, 'before': rule.before,
                                'after': rule.after, 'lag': rule.lag})
        return active, firings

    def reset_stream(self, stream):
        """End an episode without discarding the learned definitions."""
        self.history.pop(stream, None)
        self.rule_history.pop(stream, None)

    @staticmethod
    def channel(name):
        prefix = name.partition(':')[0]
        if prefix == 'chunk':
            return 'text'
        if prefix in ('text', 'vision', 'audio', 'sensor'):
            return prefix
        if prefix in ('pattern', 'temporal'):
            return 'derived'
        return 'generic'

    def _sample(self, ids):
        for name in sorted(ids - self.known_ids):
            if len(self.known_ids) >= self.max_stats_ids:
                self.stats['feature_limit_skips'] += 1
                continue
            self.known_ids.add(name)
        eligible = sorted(ids & self.known_ids)
        if len(eligible) <= self.max_features:
            return tuple(eligible)
        # Reserve part of the proposal budget for reusable learned detectors.
        # The seed is persisted through the observation counter.
        rng = random.Random(self.steps)
        local = [name for name in eligible if self.channel(name) != 'derived']
        derived = [name for name in eligible if self.channel(name) == 'derived']
        local_count = min(len(local), max(self.max_features // 2,
                                          self.max_features - len(derived)))
        derived_count = self.max_features - local_count
        return tuple(sorted(rng.sample(local, local_count) + rng.sample(derived, derived_count)))

    def _counts(self, key, comparable=True):
        lag, left, right = key
        if not comparable:
            return (self.joints[key], self.before[lag, left],
                    self.after[lag, right], self.opportunities[lag])
        left_channel = self.channel(left)
        right_channel = self.channel(right)
        return (self.context_joints[key], self.context_before[lag, left, right_channel],
                self.context_after[lag, left_channel, right],
                self.context_opportunities[lag, left_channel, right_channel])

    def _match(self, key, comparable=True):
        lag, left, right = key
        joint, before, after, total = self._counts(key, comparable)
        if joint >= 4 and before and after and joint * total > 1.5 * before * after:
            return {
                'before': left, 'after': right, 'lag': lag,
                'support': joint, 'opportunities': before,
                'lift': round(joint * total / (before * after), 4),
                'basis': 'comparable_channels' if comparable else 'all_sampled_frames',
            }
        return None

    def _update_counts(self, lag, previous, sampled, unseen, matches):
        # Score each retained pair using its earlier counts. Marginals stay
        # frozen until the entire frame's pairs have been evaluated.
        for left in previous:
            for right in sampled:
                key = lag, left, right
                match = None
                if self.context_joints.get(key, 0) >= 4:
                    match = self._match(key)
                if match is None and self.joints.get(key, 0) >= 4:
                    match = self._match(key, comparable=False)
                if match:
                    matches.append(match)
                if key in self.context_joints:
                    self.context_joints[key] += 1
                else:
                    unseen.append(key)
                if key in self.joints:
                    self.joints[key] += 1
        self.opportunities[lag] += 1
        self.before.update((lag, name) for name in previous)
        self.after.update((lag, name) for name in sampled)

        # Compare observations in which both participating channels were
        # represented. A sensor-only frame is not a missed visual occurrence.
        left_channels = {self.channel(name) for name in previous}
        right_channels = {self.channel(name) for name in sampled}
        self.context_opportunities.update((lag, left, right) for left in left_channels
                                          for right in right_channels)
        self.context_before.update((lag, name, channel) for name in previous
                                   for channel in right_channels)
        self.context_after.update((lag, channel, name) for channel in left_channels
                                  for name in sampled)

    def _admit_pairs(self, unseen):
        """Give recurring proposals a small separate probation pool.

        Existing joint counts are updated regardless of proposal sampling.
        Unknown pairs must be seen on separate observation ticks before they
        compete for a slot. Discarded counts are lower bounds, so the full
        marginal counts still provide conservative association scores.
        """
        seen = set(unseen)
        fresh = []
        eligible = []
        for key in sorted(seen):
            if key in self.probation:
                support = self.probation.pop(key) + 1
                self.probation[key] = support
                if support >= self.admission_support:
                    eligible.append((support, key))
            else:
                fresh.append(key)
        if len(fresh) > self.proposal_budget:
            self.stats['proposal_budget_skips'] += len(fresh) - self.proposal_budget
            fresh = random.Random(self.steps ^ 0xC0FFEE).sample(fresh, self.proposal_budget)
        for key in fresh:
            self.probation[key] = 1
        # Sort only the small probation pool. Existing definitions and
        # confirmation trials retain their evidence when capacity is reached.
        pinned = {rule.key for rule in self.rules.values()} | set(self.trials)
        eligible.sort(key=lambda item: (-item[0], item[1]))
        victims = []
        free_slots = max(0, self.max_pairs - len(self.context_joints))
        if len(eligible) > free_slots:
            victims = heapq.nsmallest(self.admission_budget,
                                      ((count, key) for key, count in self.context_joints.items()
                                       if key not in pinned and count < eligible[0][0]))
        for support, key in eligible[:self.admission_budget]:
            if len(self.context_joints) >= self.max_pairs:
                if not victims or support <= victims[0][0]:
                    break
                _, victim = victims.pop(0)
                del self.context_joints[victim]
                if victim in self.joints:
                    del self.joints[victim]
                    self.stats['pair_evictions'] += 1
                self.stats['pair_evictions'] += 1
            self.context_joints[key] = support
            self.joints[key] = max(self.joints[key], support)
            self.probation.pop(key, None)
            self.stats['pair_admissions'] += 1
        while len(self.probation) > self.max_probation:
            self.probation.popitem(last=False)
            self.stats['probation_evictions'] += 1
        # Older checkpoints may have generic counts with no corresponding
        # comparable counter. Prefer retaining tracked comparable keys.
        excess = len(self.joints) - self.max_pairs
        if excess > 0:
            legacy = (key for key in self.joints if key not in self.context_joints)
            for key in heapq.nsmallest(excess, legacy, key=lambda key: (self.joints[key], key)):
                del self.joints[key]
                self.stats['pair_evictions'] += 1

    def _signature_allowed(self, key):
        signature = self.signature(key)
        # A composite must contribute some new timed evidence on both sides.
        lag, left, right = key
        shifted = frozenset((offset - lag, name) for offset, name in
                            self.signatures.get(left, frozenset({(0, left)})))
        current = self.signatures.get(right, frozenset({(0, right)}))
        return (not shifted <= current and not current <= shifted
                and len(signature) <= self.max_leaves
                and min(offset for offset, _ in signature) >= -self.max_span
                and signature not in self.signatures.values())

    def _archive(self, name):
        rule = self.rules.pop(name)
        signature = self.signatures.pop(name)
        self.archived[name] = {
            'definition': asdict(rule),
            'timed_leaves': sorted([offset, model_id] for offset, model_id in signature),
            'archived_at': self.steps,
        }
        self.known_ids.discard(name)
        # All active descendants are pinned. Old histories and trials must
        # also stop referring to a retired identifier.
        for histories in (self.history, self.rule_history):
            for stream, frames in histories.items():
                histories[stream] = deque(
                    (type(frame)(item for item in frame if item != name) for frame in frames),
                    maxlen=self.max_lag)
        for counter, index in ((self.before, 1), (self.after, 1),
                               (self.context_before, 1), (self.context_after, 2)):
            for key in [key for key in counter if name == key[index]]:
                del counter[key]
        for mapping in (self.joints, self.context_joints, self.trials, self.probation):
            for key in [key for key in mapping if name in key[1:] or key == rule.key]:
                del mapping[key]
        self.stats['retired'] += 1
        # Preserve definitions referenced by another archived detector.
        while len(self.archived) > self.max_archive:
            pinned = {record['definition'][part] for record in self.archived.values()
                      for part in ('before', 'after')}
            victim = next(name for name in self.archived if name not in pinned)
            del self.archived[victim]
            self.stats['forgotten'] += 1

    def _retire_stale(self, active):
        retired = []
        # Walk backward to permit stale leaves to release their parents.
        for name in reversed(tuple(self.rules)):
            rule = self.rules[name]
            if self.steps - rule.last_seen < self.stale_after or name in active:
                continue
            if any(name in (other.before, other.after) for other in self.rules.values()):
                continue
            self._archive(name)
            retired.append(name)
        return retired

    def _confirm(self, sampled, frames):
        completed = []
        channels = {self.channel(name) for name in sampled}
        for key, trial in list(self.trials.items()):
            lag, left, right = key
            if (lag <= len(frames) and left in frames[-lag]
                    and self.channel(right) in channels):
                trial.opportunities += 1
                trial.hits += right in sampled
                if trial.opportunities >= self.confirmation_opportunities:
                    completed.append((key, trial))
                    del self.trials[key]
                    continue
            if self.steps - trial.admitted >= self.trial_lifetime:
                del self.trials[key]
                self.stats['trial_expired'] += 1
        completed.sort(key=lambda item: (-item[1].hits / item[1].opportunities,
                                         item[1].baseline, item[0]))
        promoted = []
        restored = []
        for key, trial in completed:
            confidence = trial.hits / trial.opportunities
            if confidence < .75 or confidence <= 1.5 * trial.baseline:
                self.stats['confirmation_rejected'] += 1
                # Discard the pair's support so it must accumulate fresh joint
                # evidence before another trial.
                self.joints.pop(key, None)
                self.context_joints.pop(key, None)
                self.probation.pop(key, None)
                continue
            if len(self.rules) >= self.max_rules:
                self.stats['capacity_blocked'] += 1
                continue
            if not self._signature_allowed(key):
                self.stats['redundant'] += 1
                continue
            lag, left, right = key
            signature = self.signature(key)
            archived_name = next((name for name, record in self.archived.items()
                                  if signature == frozenset(map(tuple, record['timed_leaves']))), None)
            if archived_name is not None:
                record = self.archived.pop(archived_name)
                previous = record['definition']
                name = archived_name
                self.rules[name] = TemporalRule(left, right, lag, previous['created_at'],
                                                self.steps, confidence, trial.baseline,
                                                previous['hits'])
                self.stats['restored'] += 1
                restored.append(name)
            else:
                name = f'temporal:{self.next_id}'
                self.next_id += 1
                self.rules[name] = TemporalRule(left, right, lag, self.steps,
                                                self.steps, confidence, trial.baseline)
                self.stats['promoted'] += 1
                promoted.append(name)
            self.signatures[name] = signature
        return promoted, restored

    def _propose(self, matches):
        if len(self.rules) >= self.max_rules or len(self.trials) >= self.max_trials:
            return
        existing = {rule.key for rule in self.rules.values()}
        pending = {self.signature(key) for key in self.trials}
        admitted = 0
        for match in matches:
            lag, left, right = match['lag'], match['before'], match['after']
            key = lag, left, right
            if (match['basis'] != 'comparable_channels' or key in existing or key in self.trials or
                    match['support'] < .5 * match['opportunities']):
                continue
            # A rejected or retired pair may have been removed this tick.
            if key not in self.context_joints:
                continue
            if any(name.startswith('temporal:') and name not in self.rules for name in (left, right)):
                continue
            if not self._signature_allowed(key):
                continue
            signature = self.signature(key)
            if signature in pending:
                continue
            _, _, after, total = self._counts(key)
            baseline = after / total
            self.trials[key] = Confirmation(self.steps, baseline)
            pending.add(signature)
            admitted += 1
            if admitted >= 8 or len(self.trials) >= self.max_trials:
                break

    def _decay(self):
        # Halve old evidence together, preserving conservative counts for
        # the retained pairs and making room for changes in the data stream.
        for counter in (self.opportunities, self.before, self.after, self.joints,
                        self.context_opportunities, self.context_before,
                        self.context_after, self.context_joints, self.probation):
            for key in list(counter):
                counter[key] //= 2
                if not counter[key]:
                    del counter[key]

    def _remember(self, histories, stream, frame):
        frames = histories.pop(stream, deque(maxlen=self.max_lag))
        frames.append(frame)
        histories[stream] = frames
        while len(histories) > self.max_streams:
            histories.popitem(last=False)

    def observe_frame(self, stream, ids, *, learn=True, disabled=()):
        """Evaluate earlier definitions, then update evidence and admit trials.

        Frozen evaluation advances detector working memory but leaves weights,
        counts, trials and definitions unchanged. Use a separate stream or
        reset the stream between evaluation episodes.
        """
        active, firings = self.activate(stream, ids, disabled)
        matches = []
        promoted = []
        restored = []
        retired = []
        if learn:
            self.steps += 1
            for firing in firings:
                rule = self.rules[firing['model_id']]
                rule.hits += 1
                rule.last_seen = self.steps
            sampled = self._sample(active)
            frames = self.history.get(stream, ())
            unseen = []
            for lag, previous in enumerate(reversed(frames), 1):
                self._update_counts(lag, previous, sampled, unseen, matches)

            matches.sort(key=lambda item: (-item['lift'], -item['support'], item['lag'],
                                           item['before'], item['after']))
            promoted, restored = self._confirm(sampled, frames)
            retired = self._retire_stale(active)
            self._propose(matches)

            # Do not retain probes referencing a detector retired on this tick.
            unseen = [key for key in unseen
                      if all(not name.startswith('temporal:') or name in self.rules for name in key[1:])]
            self._admit_pairs(unseen)
            if self.steps % self.decay_interval == 0:
                self._decay()
            self._remember(self.history, stream, sampled)
        else:
            # An evaluation frame is not an independent training opportunity.
            self.history.pop(stream, None)
        self._remember(self.rule_history, stream, frozenset(active))
        # Keep both history pools in sync when a stream has been evicted.
        for old_stream in list(self.history):
            if old_stream not in self.rule_history:
                del self.history[old_stream]
        return {'active': sorted(active), 'firings': firings, 'matches': matches[:32],
                'promoted': promoted, 'restored': restored, 'retired': retired}

    def observe(self, stream, ids):
        """Compatibility interface for callers that inspect association scores."""
        return self.observe_frame(stream, ids)['matches']

    def definitions(self):
        return [
            {'id': name, **asdict(rule),
             'timed_leaves': sorted([offset, model_id] for offset, model_id in self.signatures[name])}
            for name, rule in self.rules.items()
        ]

    def snapshot(self):
        return {
            'history': [(stream, list(frames)) for stream, frames in self.history.items()],
            'rule_history': [(stream, [sorted(frame) for frame in frames])
                             for stream, frames in self.rule_history.items()],
            'opportunities': list(self.opportunities.items()),
            'before': list(self.before.items()),
            'after': list(self.after.items()),
            'joints': list(self.joints.items()),
            'context_opportunities': list(self.context_opportunities.items()),
            'context_before': list(self.context_before.items()),
            'context_after': list(self.context_after.items()),
            'context_joints': list(self.context_joints.items()),
            'probation': list(self.probation.items()),
            'known_ids': sorted(self.known_ids),
            'steps': self.steps,
            'rules': [(name, asdict(rule)) for name, rule in self.rules.items()],
            'archived': list(self.archived.items()),
            'next_id': self.next_id,
            'trials': [(key, asdict(trial)) for key, trial in self.trials.items()],
            'stats': dict(self.stats),
        }
