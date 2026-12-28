"""An online filter over remembered situations and an explicit unknown state.

A situation is indexed by the observation and the working cues available
then. Several situations may emit the same observation. Only one actual
transition is recorded for each adjacent pair of decisions on a stream.
"""
from collections import Counter
import json
import math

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

    def transition(self, state, action, width):
        """Return next state, probability and duration. Unseen mass stays open."""
        if state == UNKNOWN:
            return [], 1.
        rows = self.db.execute("""SELECT target,n,seconds,timed FROM belief_edges
            WHERE state=? AND action=? ORDER BY n DESC,target LIMIT ?""", (state, action, width)).fetchall()
        observed, = self.db.execute('SELECT coalesce(sum(n),0) FROM belief_edges WHERE state=? AND action=?',
                                    (state, action)).fetchone()
        end = self.db.execute('SELECT stopped FROM belief_outcomes WHERE state=? AND action=?',
                              (state, action)).fetchone()
        count = observed + 1 + (end[0] if end else 0)
        records = [(str(z), n/count, seconds/timed if timed else None) for z,n,seconds,timed in rows]
        # Terminal mass has zero continuation value. Omitted successors join
        # the unknown branch, keeping the bounded search conservative.
        return records, (1 + observed - sum(r[1] for r in rows)) / count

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

    def observe(self, frame, scope, previous, working, item, menu, effort):
        width = max(2, effort['budget']['recall'])
        # Current sensory features alone form the emission. Missing-channel
        # memory distinguishes hidden contexts with identical observations.
        terms = sorted({f.name for f in working['selected'] if len(f.name) <= 256})
        observation = identity(terms)
        signature = identity([observation, working['memory']['keys'], sorted(menu)])
        known = self.db.execute('SELECT id FROM belief_states WHERE scope=? AND signature=?',
                                (scope,signature)).fetchone()
        old = (previous or {}).get('belief') if (previous or {}).get('scope') == scope else None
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
            self.db.execute("""INSERT INTO belief_edges VALUES (?,?,?,1,?,?)
                ON CONFLICT(state,action,target) DO UPDATE SET n=n+1,seconds=seconds+excluded.seconds,
                timed=timed+excluded.timed""", (old['state'],previous['action'],state,gap or 0.,int(gap is not None)))
            # Validate the previously committed forecast, before any planning.
            forecast = old.get('observation_probabilities', {})
            if forecast:
                for outcome, probability in forecast.items():
                    hit = observation == outcome if outcome != UNKNOWN else observation not in forecast
                    self.effort.calibrate('observation', probability, hit)
        return dict(state=state, prior=prior, posterior=posterior, entropy=uncertainty(posterior),
                    unknown=posterior.get(UNKNOWN, 0.), observation=observation,
                    surprised=rejected, context=identity([scope,sorted(k for k in posterior if k != UNKNOWN)]),
                    duration=timing.get('expected'), previous=old and old.get('pending_inquiry'))

    def values(self, key):
        if key == UNKNOWN:
            return {}
        return {a: total/n for a,n,total in self.db.execute(
            'SELECT action,n,total FROM belief_outcomes WHERE state=?', (key,))}

    def rate(self, situation, decision, action, reward, terminal, source):
        z = situation['state']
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
