"""A second online learner for deciding which computations to repeat."""
import json
import math

from .expert_learning import adjust, fraction, gate
from .expert_library import dump


class Effort:
    jobs = ('recall', 'experts', 'simulation', 'replay', 'investigation')

    def __init__(self, db):
        self.db = db
        db.executescript("""
            CREATE TABLE IF NOT EXISTS specialist_effort (
                scope TEXT, job TEXT, evidence TEXT NOT NULL, PRIMARY KEY(scope,job));
            CREATE TABLE IF NOT EXISTS specialist_calibration (
                target TEXT, bucket INTEGER, predictions INTEGER, expected REAL, observed REAL,
                PRIMARY KEY(target,bucket));
        """)

    @staticmethod
    def empty():
        return dict(avoided=0., cost=0., trials=0, blend=gate(), recent=0., slower=0.)

    def state(self, scope):
        result = {k: self.empty() for k in self.jobs}
        for k, data in self.db.execute('SELECT job,evidence FROM specialist_effort WHERE scope=?', (scope,)):
            result[k] = json.loads(data)
        return result

    def learn(self, scope, job, cheap, costly, target, cost, *, previous=None, mass=1.):
        """The two predictions must refer to the same later observation."""
        if not cost:
            return
        stats = self.state(scope)[job]
        gain = (cheap-target)**2 - (costly-target)**2
        if previous is None:
            adjust(stats['blend'], cheap, costly, target, .98, mass)
            stats['avoided'] = .98**mass * stats['avoided'] + mass*gain
            stats['cost'] = .98**mass * stats['cost'] + cost
            stats['mass'] = stats.get('mass',stats['trials']) + mass
            stats['trials'] += 1
            stats['recent'] = .75**mass * stats['recent'] + mass*gain
            stats['slower'] = .97**mass * stats['slower'] + mass*gain
        else:
            # Late payoffs revise the estimate without buying a second trial.
            difference = gain - ((cheap-previous)**2 - (costly-previous)**2)
            stats['avoided'] += difference
            stats['recent'] += difference
            stats['slower'] += difference
            stats['blend']['cross'] += (costly-cheap) * (target-previous)
        self.db.execute('INSERT OR REPLACE INTO specialist_effort VALUES (?,?,?)',
                        (scope, job, dump(stats)))

    def allocate(self, scope, resources):
        state = self.state(scope)
        priorities = {}
        for job, v in state.items():
            # Diminishing exploration preserves a share for alternatives
            # which have received too few opportunities to show their value.
            priorities[job] = (max(0., v['avoided']) / (1 + v['cost']) +
                               1 / math.sqrt(1 + v.get('mass',v['trials'])))
        total = sum(priorities.values())
        units = max(1, resources['planning'] - len(priorities))
        work = {k: 1 + int(units*value/total) for k, value in priorities.items()}
        for key in sorted(priorities, key=lambda k: -(units*priorities[k]/total % 1))[
                :max(0, resources['planning']-sum(work.values()))]:
            work[key] += 1
        weights = {k: fraction(v['blend']) if v['recent'] >= 0 else 0. for k,v in state.items()}
        cap = max(1, math.isqrt(work['simulation']))
        if state['simulation']['recent'] < 0:
            cap = max(1, cap//2)
        return dict(budget=work, weights=weights, horizon=1+cap,
                    signals=[f"observer/{k}/{int(v['recent']>0)-int(v['recent']<0)}"
                             for k,v in state.items() if v['trials']])

    def calibrate(self, target, probability, observed):
        bucket = min(9, max(0, int(10 * probability)))
        self.db.execute("""INSERT INTO specialist_calibration VALUES (?,?,1,?,?)
            ON CONFLICT(target,bucket) DO UPDATE SET predictions=predictions+1,
            expected=expected+excluded.expected,observed=observed+excluded.observed""",
                        (target, bucket, probability, int(observed)))

    def reliability(self):
        result = {}
        for head, bin_id, n, forecast, observed in self.db.execute("""SELECT target,bucket,predictions,
                expected,observed FROM specialist_calibration ORDER BY target,bucket"""):
            result.setdefault(head, []).append(dict(bucket=bin_id, trials=n, predicted=forecast/n,
                                                    observed=observed/n))
        return result
