"""Bounded online shortest-path planning for deterministic observations."""
from collections import deque
import random
from .policy import Decision


class TransitionPolicy:
    def __init__(self, actions, seed, limit=2048, share=True, *, scoped=False):
        self.actions = tuple(actions)
        self.edges = {}
        self.limit = limit
        self.rng = random.Random(seed)
        self.corrections = 0
        self.share = share
        self.remappings = 0
        self.scoped = scoped
        self.witnesses = {}
        self.outcome_counts = {}
        self.scored_outcomes = 0
        self.squared_error = 0.
        self.timeouts = 0
        self.capacity_skips = 0

    def _scope(self, state, action, other, index, expected):
        # Normalize the pair so either action can supply evidence. Keep only
        # the latest two distinct contexts for each effect and direction.
        pair = frozenset((action, other))
        key = (len(state), index, pair)
        direction = frozenset(expected.items())
        context = state[:index] + state[index + 1:]
        old, recent = self.witnesses.get(key, (None, []))
        if old != direction:
            recent = []
        recent = [c for c in recent if c != context][-1:] + [context]
        if key not in self.witnesses and len(self.witnesses) >= self.limit:
            del self.witnesses[next(iter(self.witnesses))]
        self.witnesses[key] = direction, recent
        return [set(values) for values in zip(*recent)]

    def _remap(self, state, action, successor):
        # Infer an exchange only from an exact alternative prediction. Restrict
        # propagation to the same changed fields, preserving other action uses.
        previous = self.edges.get((state, action))
        if previous is None or successor in (None, previous, state):
            return
        if len(previous) != len(state) or len(successor) != len(state):
            return
        alternatives = [a for a in self.actions if self.edges.get((state, a)) == successor]
        if len(alternatives) != 1:
            return
        other = alternatives[0]
        changed = {i for i, (old, new) in enumerate(zip(previous, successor)) if old != new}
        if len(changed) != 1:
            return
        index = next(iter(changed))
        # A self-loop on this field can also mean an obstacle or a boundary.
        # Require evidence for two distinct changes before sharing a correction.
        if state[index] in (previous[index], successor[index]):
            return
        # Share only matching effects. A newly explored context may already
        # have the correct mapping when older predictions start to fail.
        def effect(origin, target):
            before, after = origin[index], target[index]
            try:
                return float(after) - float(before)
            except (TypeError, ValueError):
                return before, after

        expected = {action: effect(state, previous), other: effect(state, successor)}
        scope = self._scope(state, action, other, index, expected) if self.scoped else None
        origins = {origin for origin, a in self.edges if a in (action, other)}
        for origin in origins:
            if len(origin) != len(state):
                continue
            if scope is not None:
                context = origin[:index] + origin[index + 1:]
                if any(allowed is not None and value not in allowed for value, allowed in zip(context, scope)):
                    continue
            first, second = (origin, action), (origin, other)
            targets = [self.edges[key] for key in (first, second) if key in self.edges]
            if any(t is None or len(t) != len(state) for t in targets):
                continue
            changing = [a for a in (action, other) if (origin, a) in self.edges
                        and self.edges[origin, a][index] != origin[index]]
            if not changing or any(effect(origin, self.edges[origin, a]) != expected[a]
                                   for a in changing):
                continue
            if len(targets) == 2:
                differences = {i for i, (x, y) in enumerate(zip(*targets)) if x != y}
                if differences == changed:
                    self.edges[first], self.edges[second] = self.edges[second], self.edges[first]
            elif first in self.edges:
                self.edges[second] = self.edges.pop(first)
            else:
                self.edges[first] = self.edges.pop(second)
        self.remappings += 1

    def observe_terminal(self, state, action, reward, *, truncated=False):
        """Score the prior success estimate before incorporating the outcome."""
        if truncated:
            self.timeouts += 1
            return
        key = state, action
        if key not in self.outcome_counts and len(self.outcome_counts) >= self.limit:
            self.capacity_skips += 1
            return
        wins, losses = self.outcome_counts.get(key, (0., 0.))
        probability = (1 + wins) / (2 + wins + losses)
        success = reward > 0
        error = abs(int(success) - probability)
        self.squared_error += error ** 2
        self.scored_outcomes += 1
        # Unexpected outcomes discount old evidence more strongly.
        retain = 1 - error
        self.outcome_counts[key] = wins * retain + success, losses * retain + (not success)
        if success:
            self.observe(state, action, reward, None)

    def status(self):
        return dict(edges=len(self.edges), terminal_contexts=len(self.outcome_counts),
                    limit_per_table=self.limit, capacity_skips=self.capacity_skips,
                    observed_outcomes=self.scored_outcomes, timeouts=self.timeouts,
                    mean_squared_error=(self.squared_error / self.scored_outcomes
                                        if self.scored_outcomes else None))

    def observe(self, state, action, reward, successor):
        # A timeout censors the successor. Do not overwrite an observed transition.
        if successor is None and reward <= 0:
            return
        key = (state, action)
        if successor is not None:
            # A real successor supersedes an earlier terminal interpretation.
            self.outcome_counts.pop(key, None)
        if key in self.edges:
            self.corrections += self.edges[key] != successor
            if self.share:
                self._remap(state, action, successor)
        elif len(self.edges) >= self.limit:
            self.capacity_skips += 1
            return
        self.edges[key] = successor

    def choose(self, state, learn=True):
        # Search each reachable state once. Keep the first action of each path.
        queue = deque([(state, None, 0)])
        visited = {state}
        frontier = []
        nearest = None
        while queue:
            current, first, depth = queue.popleft()
            for action in self.actions:
                start = action if first is None else first
                key = current, action
                wins, losses = self.outcome_counts.get(key, (0., 0.))
                if losses > wins:
                    continue
                if key not in self.edges:
                    if nearest is None:
                        nearest = depth
                    if depth == nearest:
                        frontier.append(start)
                    continue
                successor = self.edges[key]
                if successor is None:
                    return Decision(start, {'goal_distance': depth + 1}, 1., False)
                if successor not in visited:
                    visited.add(successor)
                    queue.append((successor, start, depth + 1))
        options = frontier or self.actions
        chosen = self.rng.choice(options) if learn else options[0]
        probability = options.count(chosen) / len(options) if learn else 1.
        return Decision(chosen, {'frontier_distance': (nearest or 0) + 1}, probability, learn)


class AdaptivePlanner:
    """Select a transition map by recent prediction errors on executed actions."""

    def __init__(self, source, window=32):
        from copy import deepcopy

        if window < 1:
            raise ValueError('window must be positive')
        self.maps = {}
        for name in ('global', 'scoped', 'local'):
            policy = deepcopy(source)
            policy.share = name != 'local'
            policy.scoped = name == 'scoped'
            self.maps[name] = policy
        self.history = deque(maxlen=window)
        self.selected = 'global'
        self.switches = 0

    def choose(self, state, learn=True):
        return self.maps[self.selected].choose(state, learn)

    def observe(self, state, action, reward, successor):
        if successor is None and reward <= 0:
            return
        key = state, action
        # A missing prediction gets half loss. Equal losses carry no information
        # about which map to use and should not displace earlier evidence.
        losses = tuple(0.5 if key not in p.edges else int(p.edges[key] != successor)
                       for p in self.maps.values())
        if len(set(losses)) > 1:
            self.history.append(losses)
            totals = dict(zip(self.maps, map(sum, zip(*self.history))))
            best = min(totals, key=totals.get)
            if totals[best] < totals[self.selected]:
                self.selected = best
                self.switches += 1
        for policy in self.maps.values():
            policy.observe(state, action, reward, successor)


class ContextModel:
    """Reusable projection of an observation onto learned context fields."""

    def __init__(self, width, fields):
        self.width = width
        self.fields = tuple(fields)

    def __call__(self, state):
        if len(state) != self.width:
            raise ValueError('context model requires the source observation layout')
        return tuple(state[i] for i in self.fields)


class LearnedScope(TransitionPolicy):
    """Find a small set of fields that separates conflicting action exchanges."""

    def __init__(self, actions, seed, limit=2048):
        super().__init__(actions, seed, limit, scoped=True)
        self.fields = {}
        self.extend = True
        self.history_limit = limit

    def models(self):
        return {key: ContextModel(key[0], fields) for key, fields in self.fields.items()}

    @classmethod
    def from_source(cls, source):
        from copy import deepcopy
        policy = cls(source.actions, 0, source.limit)
        policy.edges = deepcopy(source.edges)
        policy.outcome_counts = deepcopy(source.outcome_counts)
        policy.rng.setstate(source.rng.getstate())
        return policy

    def _scope(self, state, action, other, index, expected):
        from itertools import combinations
        key = (len(state), index, frozenset((action, other)))
        if key not in self.witnesses and len(self.witnesses) >= self.limit:
            oldest = next(iter(self.witnesses))
            del self.witnesses[oldest]
            self.fields.pop(oldest, None)
        history = self.witnesses.setdefault(key, {})
        context = state[:index] + state[index + 1:]
        history.pop(context, None)
        history[context] = frozenset(expected.items())
        if len(history) > self.history_limit:
            del history[next(iter(history))]

        # Each pair with opposing effects must differ on a selected field.
        columns = range(len(context))
        conflicts = {frozenset(i for i in columns if a[i] != b[i])
                     for (a, x), (b, y) in combinations(history.items(), 2) if x != y}
        # A one-field contrast forces that field into every valid solution.
        forced = {next(iter(diff)) for diff in conflicts if len(diff) == 1}
        if self.extend and len(forced) > 2:
            conflicts = {diff for diff in conflicts if diff.isdisjoint(forced)}
        else:
            forced = set()
        selected = tuple(columns)
        for size in range(0 if forced else 3):
            match = next((subset for subset in combinations(columns, size)
                          if all(not diff.isdisjoint(subset) for diff in conflicts)), None)
            if match is not None:
                selected = match
                break
        else:
            if self.extend:
                # Avoid enumerating larger combinations. Cover the most
                # unresolved disagreements per added observation field.
                chosen = list(forced)
                while conflicts:
                    best = max(columns, key=lambda i: sum(i in diff for diff in conflicts))
                    chosen.append(best)
                    conflicts = {diff for diff in conflicts if best not in diff}
                selected = tuple(sorted(chosen))
        self.fields[key] = tuple(i if i < index else i + 1 for i in selected)
        return [{context[i]} if i in selected else None for i in columns]
