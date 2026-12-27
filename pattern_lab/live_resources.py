"""Reallocate a fixed envelope of work using observations made after predictions."""
import math
import os

from .live_credit import credit


class Resources:
    # One share represents roughly 1/16 of a subsystem's original work budget.
    # Maintain a floor for discovery. The sum of shares, including floors, is fixed.
    scales = dict(memory=1, planning=2, credit=2, arithmetic=1, retention=2)
    floor = 8

    def __init__(self, db):
        self.db = db
        self.pool = self.configured_pool()
        db.execute("""CREATE TABLE IF NOT EXISTS live_resource_evidence (
            scope TEXT, resource TEXT, benefit REAL, work REAL, samples REAL, tick INTEGER,
            PRIMARY KEY(scope,resource))""")

    @classmethod
    def configured_pool(cls):
        return cls.validate(int(os.getenv('PATTERN_LAB_WORK_SHARES', '80')))

    @classmethod
    def validate(cls, pool):
        if type(pool) is not int or not cls.floor * len(cls.scales) <= pool <= 160:
            raise ValueError('PATTERN_LAB_WORK_SHARES must be an integer from 40 to 160')
        return pool

    def record(self, scope, resource, benefit, work, tick, prior=None):
        # Work is measured in multiples of the original budget, independent
        # of host speed. Anchor forgetting to observation time, even for late ratings.
        # Retain harmful evidence too. Late corrections replace the exact
        # original contribution without charging the work a second time.
        gain = min(1., max(-1., benefit))
        if prior is not None:
            gain -= min(1., max(-1., prior))
        credit(self.db, 'live_resource_evidence', dict(scope=scope, resource=resource),
               dict(benefit=gain, work=max(0., work) if prior is None else 0.,
                    samples=int(prior is None)), tick, decay=.995)

    def allocate(self, scope, sensors=True, *, evidence=None, actions=True, tick=0):
        rows = self.db.execute("""SELECT resource,benefit,work,samples,tick FROM live_resource_evidence
            WHERE scope=?""", (scope,))
        stats = {}
        for name, gain, work, n, last in rows:
            factor = .995 ** max(0, tick - last)
            stats[name] = gain * factor, work * factor, n * factor
        scores = {}
        for name in self.scales:
            gain, work, n = stats.get(name, (0., 0., 0.))
            # Shrink sparse evidence towards one exploratory trial. Idle
            # capacity is available immediately to other kinds of work.
            opportunity = 1 / math.sqrt(1 + n)
            scores[name] = (max(0., gain) + opportunity) / (1 + work)
        if not sensors:
            scores['arithmetic'] = scores['retention'] = 0.
        if not actions:
            scores['planning'] = scores['credit'] = 0.
        if evidence is not None:
            for name, priority in scores.items():
                benefit, work, samples = stats.get(name, (0., 0., 0.))
                evidence[name] = dict(benefit=benefit, work=work, samples=samples, priority=priority)
        # Episode length must never reserve all the discretionary work.
        # Excess credit is processed in further chunks with the same limit.
        spare = self.pool - self.floor * len(scores)
        total = sum(scores.values())
        fractions = {k: spare * value / total for k, value in scores.items()}
        shares = {k: self.floor + int(part) for k, part in fractions.items()}
        by_remainder = sorted(shares, key=lambda k: fractions[k] % 1, reverse=True)
        for k in by_remainder[:self.pool - sum(shares.values())]:
            shares[k] += 1
        return {k: shares[k] * scale for k, scale in self.scales.items()}
