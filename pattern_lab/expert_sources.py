"""Contextual reliability for conflicting accounts of the same skill."""
import json

from .expert_learning import adjust, fraction, gate
from .expert_library import dump


class Sources:
    def __init__(self, db):
        self.db = db
        db.executescript("""
            CREATE TABLE IF NOT EXISTS specialist_sources (
                expert INTEGER, fingerprint TEXT, origin TEXT,
                PRIMARY KEY(expert,fingerprint,origin));
            CREATE TABLE IF NOT EXISTS specialist_reliability (
                expert INTEGER, fingerprint TEXT, scope TEXT, evidence TEXT,
                PRIMARY KEY(expert,fingerprint,scope));
            CREATE TABLE IF NOT EXISTS specialist_overlap (
                first INTEGER, second INTEGER, count REAL, PRIMARY KEY(first,second));
        """)

    def account(self, ident, key, scope):
        row = self.db.execute("""SELECT evidence FROM specialist_reliability
            WHERE expert=? AND fingerprint=? AND scope=?""", (ident,key,scope)).fetchone()
        return json.loads(row[0]) if row else dict(samples=0, gain=0., recent=0., loss=0., blend=gate())

    def advise(self, ident, scope, local, *, signal=None):
        # One prediction per distinct teaching record, even if several
        # parents passed the same record on. They share one specialist vote.
        if signal is None:
            rows = self.db.execute("""SELECT fingerprint,seed FROM expert_teachers
                WHERE expert=? AND seed IS NOT NULL ORDER BY fingerprint""", (ident,))
        else:
            rows = self.db.execute("""SELECT fingerprint,low+(high-low)*? FROM signal_priors
                WHERE expert=? ORDER BY fingerprint""", (signal,ident))
        proposals = []
        low = high = local
        numerator, denominator = local, 1.
        for key, value in rows:
            evidence = self.account(ident, key, scope)
            confidence = max(0., min(evidence['gain'], 4*evidence['recent']))
            share = confidence * fraction(evidence['blend'])
            numerator += share * value
            denominator += share
            low, high = min(low, value), max(high, value)
            proposals.append(dict(key=key, forecast=value, share=share, trials=evidence['samples']))
        return numerator/denominator, proposals, high-low

    def learn(self, receipt, scope, actual, mass=1.):
        local = receipt['local']
        for source in receipt['sources']:
            forecast = source['forecast']
            ident, key = receipt['id'], source['key']
            record = self.account(ident, key, scope)
            adjust(record['blend'], local, forecast, actual, .98, mass)
            loss = (forecast - actual)**2
            gain = (local - actual)**2 - loss
            record['gain'] = .98**mass * record['gain'] + mass*gain
            record['recent'] = .75**mass * record['recent'] + mass*gain
            record['mass'] = record.get('mass',record['samples']) + mass
            record['loss'] += mass*loss
            record['samples'] += 1
            self.db.execute('INSERT OR REPLACE INTO specialist_reliability VALUES (?,?,?,?)',
                            (ident, key, scope, dump(record)))

    def overlap(self, offers, learn=False):
        """Discount duplicated evidence even for independently named rules."""
        for i, r in enumerate(offers):
            shared = 0.
            for other in offers[:i] + offers[i+1:]:
                pair = tuple(sorted((r['id'],other['id'])))
                if learn:
                    if r['id'] < other['id']:
                        self.db.execute("""INSERT INTO specialist_overlap VALUES (?,?,1)
                            ON CONFLICT(first,second) DO UPDATE SET count=count+1""", pair)
                    continue
                row = self.db.execute('SELECT count FROM specialist_overlap WHERE first=? AND second=?',
                                      pair).fetchone()
                if row:
                    shared += min(1., row[0] / max(1,r['trials'],other['trials']))
            if not learn:
                r['confidence'] /= 1 + shared

    def explain(self, ident, *, signal=False):
        if signal:
            rows = self.db.execute("""SELECT t.fingerprint,s.origin,t.low,t.high,r.scope,r.evidence
                FROM signal_priors t LEFT JOIN specialist_sources s USING(expert,fingerprint)
                LEFT JOIN specialist_reliability r USING(expert,fingerprint)
                WHERE t.expert=? ORDER BY t.fingerprint LIMIT 64""", (ident,))
            return [dict(fingerprint=k,source=source,forecast=[low,high],scope=scope,
                         evidence=json.loads(body) if body else None)
                    for k,source,low,high,scope,body in rows]
        return [dict(fingerprint=key, source=origin, forecast=seed, scope=scope,
                     evidence=json.loads(evidence) if evidence else None)
                for key,origin,seed,scope,evidence in self.db.execute("""
                    SELECT t.fingerprint,s.origin,t.seed,r.scope,r.evidence FROM expert_teachers t
                    LEFT JOIN specialist_sources s USING(expert,fingerprint)
                    LEFT JOIN specialist_reliability r USING(expert,fingerprint)
                    WHERE t.expert=? ORDER BY t.fingerprint LIMIT 64""", (ident,))]
