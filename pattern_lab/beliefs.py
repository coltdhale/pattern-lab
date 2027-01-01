"""An online filter over remembered situations and an explicit unknown state.

A situation is indexed by the observation and the working cues available
then. Several situations may emit the same observation. Only one actual
transition is recorded for each adjacent pair of decisions on a stream.
"""
from collections import Counter
import json
import math

from .belief_transfer import Sharing
from .expert_library import dump
from .live_features import identity

UNKNOWN = '0'


def normalize(values):
    total = sum(values.values())
    return {k: v/total for k, v in values.items() if v > 0} if total else {UNKNOWN: 1.}


def uncertainty(weights):
    return -sum(v * math.log(v) for v in weights.values() if v > 0)


def mixture(weights, estimates, default=0.):
    return sum(p * estimates.get(key, default) for key, p in weights.items())


class Beliefs:
    def __init__(self, db, effort):
        self.db = db
        self.effort = effort
        db.executescript("""
            CREATE TABLE IF NOT EXISTS belief_states (
                id INTEGER PRIMARY KEY, scope TEXT, signature TEXT, observation TEXT, terms TEXT,
                actions TEXT, visits INTEGER, last INTEGER, UNIQUE(scope,signature));
            CREATE INDEX IF NOT EXISTS belief_alias ON belief_states(scope,observation,last DESC);
            CREATE TABLE IF NOT EXISTS belief_terms (
                feature TEXT, state INTEGER, PRIMARY KEY(feature,state));
            CREATE TABLE IF NOT EXISTS belief_edges (
                state INTEGER, action TEXT, target INTEGER, n INTEGER, seconds REAL, timed INTEGER,
                PRIMARY KEY(state,action,target));
            CREATE INDEX IF NOT EXISTS belief_likely ON belief_edges(state,action,n DESC);
            CREATE TABLE IF NOT EXISTS belief_outcomes (
                state INTEGER, action TEXT, n INTEGER, total REAL, stopped INTEGER,
                squared REAL, PRIMARY KEY(state,action));
            CREATE TABLE IF NOT EXISTS belief_accounts (
                state INTEGER, action TEXT, result REAL, source TEXT, n INTEGER,
                first INTEGER, last INTEGER, PRIMARY KEY(state,action,result,source));
            CREATE TABLE IF NOT EXISTS belief_surprises (
                decision INTEGER PRIMARY KEY, scope TEXT, observation TEXT, mass REAL, detail TEXT);
            CREATE TABLE IF NOT EXISTS belief_inquiries (
                scope TEXT, context TEXT, action TEXT, samples INTEGER, gain REAL, change REAL,
                PRIMARY KEY(scope,context,action));
        """)

        self.sharing = Sharing(db)

    def transition(self, state, action, width):
        if state == UNKNOWN:
            return [], 1.
        return self.sharing.transition(state, action, width)

    def signals(self, state):
        return self.sharing.signals(int(state))

    def features(self, state):
        if state == UNKNOWN:
            return (), (), None
        row = self.db.execute('SELECT terms,actions,observation FROM belief_states WHERE id=?',
                              (state,)).fetchone()
        return (json.loads(row[0]), json.loads(row[1]), row[2]) if row else ((), (), None)

    def _recall(self, scope, observation, features, width):
        rows = self.db.execute("""SELECT id FROM belief_states WHERE scope=? AND observation=?
                ORDER BY last DESC LIMIT ?""", (scope, observation, width))
        found = [str(r[0]) for r in rows]
        # Search a bounded list for each shared cue. A common word alone can
        # nominate a memory but never earns an independent vote per occurrence.
        counts = Counter()
        for term in features[:width*2]:
            for i, in self.db.execute("""SELECT t.state FROM belief_terms t JOIN belief_states s
                    ON s.id=t.state WHERE t.feature=? AND s.scope=? ORDER BY t.state DESC LIMIT ?""",
                                      (term, scope, width)):
                counts[str(i)] += 1
        found.extend(k for k, _ in counts.most_common(width))
        return list(dict.fromkeys(found))[:width]

    def observe(self, frame, scope, previous, working, item, menu, effort, *, capability=None):
        self.sharing.clear()
        width = max(2, effort['budget']['recall'])
        # Current sensory features alone form the emission. Missing-channel
        # memory distinguishes hidden contexts with identical observations.
        terms = sorted({f.name for f in working.get('observed', working['selected']) if len(f.name) <= 256})
        observation = identity(terms)
        signature = identity([observation, working['memory']['keys'], sorted(menu)])
        if capability:
            signature = identity(['capabilities',capability,sorted(menu)])
        known = self.db.execute('SELECT id FROM belief_states WHERE scope=? AND signature=?',
                                (scope,signature)).fetchone()
        old = (previous or {}).get('belief') if (previous or {}).get('scope') == scope else None
        if item.get('reset_context'):
            old = None
        proposals = Counter()
        if old:
            for key, probability in old['posterior'].items():
                edges, unexplained = self.transition(key, previous['action'], width)
                proposals[UNKNOWN] += probability * unexplained
                for dest, weight, _ in edges:
                    proposals[dest] += probability * weight
        else:
            proposals[UNKNOWN] = 1.
        nearby = self._recall(scope, observation, terms, width)
        if known:
            nearby = list(dict.fromkeys([str(known[0]), *nearby]))
        # Split an open-world prior between retrieval and genuinely new
        # situations. Never let a large memory eliminate the unknown option.
        unseen = proposals.pop(UNKNOWN, 0.)
        reserve = unseen / (1 + len(nearby))
        for key in nearby:
            proposals[key] += reserve
        likely = proposals.most_common(width)
        remaining = reserve + max(0., sum(proposals.values()) - sum(v for _, v in likely))
        prior = normalize(dict(likely + [(UNKNOWN, max(1e-9, remaining))]))
        observed = set(terms)
        scores = {UNKNOWN: prior[UNKNOWN] / (1 + len(terms))}
        for key, mass in prior.items():
            if key == UNKNOWN:
                continue
            saved, _, emitted = self.features(key)
            # Compare the actual selected signals. The full trace contains
            # inferred associates and cannot establish a sensory match.
            saved = self.signals(key) or saved
            shared = len(observed.intersection(saved))
            # Smoothed empirical emission with an overlap kernel for partial
            # observations. All the correlated terms enter one likelihood.
            support, = self.db.execute('SELECT visits FROM belief_states WHERE id=?', (key,)).fetchone()
            similarity = shared / max(1, len(observed.union(saved)))
            likelihood = (support * int(emitted == observation) + similarity) / (1 + support)
            scores[key] = mass * likelihood
        posterior = normalize(scores)
        rejected = known is None and (not likely or posterior.get(UNKNOWN, 0.) >=
                                      max((p for k,p in posterior.items() if k != UNKNOWN), default=0.))
        # Only after prediction and conditioning may this observation alter
        # the counts. Even the first occurrence can be a future explanation.
        stored = [k for k in frame['terms'] if not k.startswith(('prior/', 'observer/'))]
        if known:
            state = known[0]
            self.db.execute('UPDATE belief_states SET visits=visits+1,last=? WHERE id=?',
                            (frame['decision'], state))
        else:
            state = self.db.execute("""INSERT INTO belief_states
                (scope,signature,observation,terms,actions,visits,last) VALUES (?,?,?,?,?,1,?)""",
                (scope,signature,observation,dump(stored),dump(menu),frame['decision'])).lastrowid
            self.db.executemany('INSERT OR IGNORE INTO belief_terms VALUES (?,?)', ((t,state) for t in terms))
        if rejected:
            self.db.execute('INSERT INTO belief_surprises VALUES (?,?,?,?,?)',
                            (frame['decision'],scope,observation,posterior.get(UNKNOWN,0.),dump(prior)))
            self.db.execute("""DELETE FROM belief_surprises WHERE decision IN (
                SELECT decision FROM belief_surprises ORDER BY decision DESC LIMIT -1 OFFSET 512)""")
        timing = item.get('timing') or {}
        gap = timing.get('gap')
        if old:
            checks = old.get('transition_checks', ())
            if checks:
                self.sharing.learn(scope, previous['action'], 'transition',
                    ((base, options, float(cue in observed)) for cue, base, options in checks))
            self.db.execute("""INSERT INTO belief_edges VALUES (?,?,?,1,?,?)
                ON CONFLICT(state,action,target) DO UPDATE SET n=n+1,seconds=seconds+excluded.seconds,
                timed=timed+excluded.timed""", (old['state'],previous['action'],state,gap or 0.,int(gap is not None)))
            # Validate the previously committed forecast, before any planning.
            pending = old.get('pending_inquiry') or {}
            if pending.get('question') and pending.get('positive') is not None:
                self.effort.calibrate('question',pending['positive'],pending['question'] in observed)
            forecast = old.get('observation_probabilities', {})
            if forecast:
                for outcome, probability in forecast.items():
                    hit = observation == outcome if outcome != UNKNOWN else observation not in forecast
                    self.effort.calibrate('observation', probability, hit)
        # The new edge becomes available for this decision after scoring
        # the preceding forecast. Rollouts use a fresh read-only cache.
        self.sharing.clear()
        return dict(state=state, signals=terms, prior=prior, posterior=posterior, entropy=uncertainty(posterior),
                    unknown=posterior.get(UNKNOWN, 0.), observation=observation,
                    surprised=rejected, context=identity([scope,sorted(k for k in posterior if k != UNKNOWN)]),
                    duration=timing.get('expected'), previous=old and old.get('pending_inquiry'))

    def values(self, key):
        if key == UNKNOWN:
            return {}
        estimates = self.sharing.rewards(key)
        return {action: forecast[1] for action, forecast in estimates.items()}

    def issue(self, situation, action):
        """Attach transition checks to the stream and reward checks to the decision."""
        guesses = self.sharing.issue(situation['state'], action)
        situation['transition_checks'] = guesses['transition']
        return guesses['reward']

    def summary(self):
        result = self.sharing.summary()
        trials, changes = self.db.execute("""SELECT coalesce(sum(samples),0),coalesce(sum(change),0)
            FROM belief_inquiries""").fetchone()
        result['inquiry'] = dict(graded=trials, changed=changes)
        return result

    def rate(self, situation, decision, action, reward, terminal, source):
        z = situation['state']
        frozen = situation.get('sharing')
        if frozen:
            scope, = self.db.execute('SELECT scope FROM belief_states WHERE id=?', (z,)).fetchone()
            base, _, options = frozen
            self.sharing.learn(scope, action, 'reward', [(base, options, reward)])
        self.sharing.clear()
        self.db.execute("""INSERT INTO belief_outcomes VALUES (?,?,1,?,?,?)
            ON CONFLICT(state,action) DO UPDATE SET n=n+1,total=total+excluded.total,
            stopped=stopped+excluded.stopped,squared=squared+excluded.squared""",
                        (z,action,reward,int(bool(terminal)),reward**2))
        self.db.execute("""INSERT INTO belief_accounts VALUES (?,?,?,?,1,?,?)
            ON CONFLICT(state,action,result,source) DO UPDATE SET n=n+1,last=excluded.last""",
                        (z,action,reward,source,decision,decision))

    def accounts(self, state):
        features, menu, _ = self.features(str(state))
        rows = self.db.execute("""SELECT action,result,source,n,first,last FROM belief_accounts
            WHERE state=? ORDER BY n DESC,last DESC LIMIT 128""", (state,))
        return dict(state=state, features=features, actions=menu,
                    outcomes=[dict(action=a, result=r, source=s, count=n, first=f, last=l)
                              for a,r,s,n,f,l in rows])
