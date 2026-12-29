"""Bounded predictive sharing between distinct remembered situations.

Keep each observation, transition and reward at its original state. Retrieve
other states through the observation and inverted feature indexes. A source
can appear once in a forecast even if many of its features match.
"""
from collections import Counter, defaultdict
from itertools import zip_longest
import math


def representatives(features, limit):
    """Interleave feature families so a dense channel cannot take all slots."""
    groups = defaultdict(list)
    for term in features:
        groups[term.partition('/')[0]].append(term)
    result = []
    for row in zip_longest(*groups.values()):
        for term in row:
            if term is not None:
                result.append(term)
                if len(result) == limit:
                    return result
    return result


class Sharing:
    """One decision's lookup cache and persistent, prospective trust estimates."""

    def __init__(self, db):
        self.db = db
        db.executescript("""
            CREATE INDEX IF NOT EXISTS belief_senses ON belief_terms(state,feature);
            CREATE TABLE IF NOT EXISTS belief_transfer (
                scope TEXT, action TEXT, target TEXT, level TEXT, trials INTEGER,
                covariance REAL, energy REAL, gain REAL,
                PRIMARY KEY(scope,action,target,level)) WITHOUT ROWID;
        """)
        self.clear()

    def clear(self):
        self.profiles = {}
        self.observed = {}
        self.trust = {}

    def signals(self, state):
        if state not in self.observed:
            self.observed[state] = frozenset(r[0] for r in self.db.execute(
                'SELECT feature FROM belief_terms WHERE state=?', (state,)))
        return self.observed[state]

    def donors(self, state, scope, observation):
        # Identical emissions may conceal different working memories. They
        # form a separate hypothesis from similarity in a few signals.
        aliases = {z: 'observation' for z, in self.db.execute("""
            SELECT id FROM belief_states WHERE scope=? AND observation=? AND id<>?
            ORDER BY last DESC LIMIT 8""", (scope, observation, state))}
        votes = Counter()
        cues = representatives(sorted(self.signals(state)), 12)
        for term in cues:
            # Limit before the scope filter to cap work on ubiquitous cues.
            for other, in self.db.execute("""
                SELECT s.id FROM (SELECT state FROM belief_terms WHERE feature=?
                    ORDER BY state DESC LIMIT 24) t JOIN belief_states s ON s.id=t.state
                WHERE s.scope=? AND s.id<>? AND s.observation<>?
                ORDER BY s.id DESC""", (term, scope, state, observation)):
                votes[other] += 1
        for other, _ in votes.most_common(12):
            aliases[other] = 'features'
        return aliases

    def profile(self, state):
        """Read a bounded neighborhood once per deliberation, including rollouts."""
        state = int(state)
        if state in self.profiles:
            return self.profiles[state]
        row = self.db.execute('SELECT scope,observation FROM belief_states WHERE id=?',
                              (state,)).fetchone()
        if row is None:
            return None, {}, {}
        scope, observation = row
        sources = {state: 'local', **self.donors(state, scope, observation)}
        marks = ','.join('?' for _ in sources)
        outcomes = defaultdict(dict)
        edges = defaultdict(dict)
        for z, action, n, total, stops in self.db.execute(f"""
                SELECT state,action,n,total,stopped FROM belief_outcomes
                WHERE state IN ({marks})""", tuple(sources)):
            counts = outcomes[action].setdefault(sources[z], [0, 0., 0])
            counts[0] += n
            counts[1] += total
            counts[2] += stops
        for z, action, target, n, seconds, timed in self.db.execute(f"""
                SELECT state,action,target,n,seconds,timed FROM belief_edges
                WHERE state IN ({marks})""", tuple(sources)):
            counts = edges[action].setdefault(sources[z], {}).setdefault(target, [0, 0., 0])
            counts[0] += n
            counts[1] += seconds
            counts[2] += timed
        self.profiles[state] = scope, outcomes, edges
        return self.profiles[state]

    def weight(self, scope, action, target, level, local_n, support):
        """Estimate a prior's strength independently for rewards and transitions."""
        key = scope, action, target, level
        if key not in self.trust:
            self.trust[key] = self.db.execute("""
                SELECT covariance,energy FROM belief_transfer
                WHERE scope=? AND action=? AND target=? AND level=?""", key).fetchone() or (0., 0.)
        cross, energy = self.trust[key]
        # Regularize weak estimates toward the narrower explanation. Local
        # observations override even reliable generalizations as they accrue.
        initial = .5 if level == 'observation' else .25
        trust = max(0., min(1., (initial + cross) / (1. + energy)))
        return trust * min(4., math.sqrt(support)) / (1. + local_n)

    def rewards(self, state):
        scope, outcomes, _ = self.profile(state)
        result = {}
        for action, levels in outcomes.items():
            n, total, _ = levels.get('local', (0, 0., 0))
            base = total / n if n else 0.
            alternatives = {}
            for level, (count, value, _) in levels.items():
                if level != 'local':
                    alternatives[level] = (value/count,
                        self.weight(scope, action, 'reward', level, n, count))
            mass = 1 + sum(w for _, w in alternatives.values())
            estimate = (base + sum(x*w for x,w in alternatives.values())) / mass
            result[action] = (base, estimate, alternatives)
        return result

    def transition(self, state, action, width, *, issue=False):
        scope, outcomes, edges = self.profile(state)
        results = outcomes.get(action, {})
        levels = edges.get(action, {})
        weights = {'local': 1.}
        distributions = {}
        for level in ('local', 'observation', 'features'):
            stops = results.get(level, (0, 0., 0))[2]
            rows = levels.get(level, {})
            count = stops + sum(n for n, _, _ in rows.values())
            if level == 'local':
                local_n = count
            elif count:
                weights[level] = self.weight(scope, action, 'transition', level, local_n, count)
            else:
                continue
            # One unobserved successor is reserved for unfamiliar situations.
            distributions[level] = (1/(count+1), [
                (target, n/(count+1), seconds/timed if timed else None)
                for target, (n, seconds, timed) in rows.items()])
        mass = sum(weights.values())
        union = Counter()
        duration, timed_mass = Counter(), Counter()
        unknown = 0.
        for level, (missing, observations) in distributions.items():
            share = weights[level]/mass
            unknown += share * missing
            for target, probability, seconds in observations:
                p = share * probability
                union[target] += p
                if seconds is not None:
                    duration[target] += p * seconds
                    timed_mass[target] += p
        retained = union.most_common(width)
        unknown += max(0., sum(union.values()) - sum(p for _, p in retained))
        kept = [(str(z), p, duration[z]/timed_mass[z] if timed_mass[z] else None)
                for z,p in retained if p > 0.]
        if issue:
            return self.contrasts(distributions, weights)
        return kept, unknown

    def contrasts(self, distributions, weights):
        """Choose signal questions before seeing the actual successor.

        Comparisons are conditional on continuation. Share the weight of one
        observation across its simultaneous answers. Unseen mass forecasts
        an uninformative half probability for each binary firing.
        """
        if len(distributions) == 1:
            return []
        predictions = {}
        for level, (missing, edges) in distributions.items():
            picked = sorted(edges, key=lambda row: (-row[1], row[0]))[:12]
            mass = missing + sum(r[1] for r in edges)
            default = .5 * (mass - sum(r[1] for r in picked)) / mass
            presence = Counter()
            for z, p, _ in picked:
                for signal in self.signals(z):
                    presence[signal] += p/mass
            predictions[level] = default, presence
        candidates = []
        for cue in sorted(set().union(*(p.keys() for _,p in predictions.values()))):
            p = {level: default + features[cue] for level,(default,features) in predictions.items()}
            local = p.pop('local')
            spread = max(abs(x-local) for x in p.values())
            if spread > 1e-9:
                candidates.append((spread, cue, local, {k:(x,weights[k]) for k,x in p.items()}))
        return [(cue, base, choices) for _,cue,base,choices in sorted(candidates, reverse=True)[:8]]

    def issue(self, state, action):
        reward = self.rewards(state).get(action)
        transition = self.transition(state, action, 12, issue=True)
        return dict(reward=reward if reward and reward[2] else None, transition=transition)

    def learn(self, scope, action, target, samples):
        """Only frozen choice records, passed once by real feedback, reach this method."""
        changes = defaultdict(Counter)
        for base, options, actual in samples:
            for level, (estimate, weight) in options.items():
                diff = estimate - base
                adjusted = base + weight * diff / (1 + weight)
                row = changes[level]
                row['cross'] += diff * (actual - base)
                row['energy'] += diff * diff
                row['gain'] += (base - actual)**2 - (adjusted - actual)**2
                row['n'] += 1
        for level, stats in changes.items():
            self.db.execute("""
                INSERT INTO belief_transfer VALUES (?,?,?,?,1,?,?,?)
                ON CONFLICT(scope,action,target,level) DO UPDATE SET
                    trials=trials+1, covariance=.98*covariance+excluded.covariance,
                    energy=.98*energy+excluded.energy, gain=gain+excluded.gain""",
                (scope, action, target, level,
                 *[stats[k]/stats['n'] for k in ('cross','energy','gain')]))
        if changes:
            self.trust.clear()

    def summary(self):
        return {target: dict(comparisons=count, mean_gain=gain)
                for target, count, gain in self.db.execute("""
                SELECT target,sum(trials),sum(gain)/sum(trials)
                FROM belief_transfer GROUP BY target""")}
