"""Learn from actual disagreements, independently of accuracy on chosen actions.

An advisory forecast can be excellent at predicting a bad situation. Only
prospective, randomized comparisons teach whether borrowing its advice helps.
All grades use the existing learner interface. There is no task vocabulary.
"""
import math
import random

from .live_features import identity


class DecisionObserver:
    def __init__(self, db):
        self.db = db
        db.executescript("""
            CREATE TABLE IF NOT EXISTS routing_trials (
                decision INTEGER PRIMARY KEY, scope TEXT, source TEXT,
                expert INTEGER, enabled INTEGER, probability REAL, observed REAL);
            CREATE TABLE IF NOT EXISTS routing_evidence (
                scope TEXT, source TEXT, enabled INTEGER,
                n INTEGER, mass REAL, square REAL, total REAL,
                PRIMARY KEY(scope,source,enabled)) WITHOUT ROWID;
            CREATE TABLE IF NOT EXISTS routing_influence (
                expert INTEGER, scope TEXT, offers INTEGER, pivotal INTEGER,
                PRIMARY KEY(expert,scope)) WITHOUT ROWID;
        """)

    def evidence(self, scope, source):
        arms = {}
        for enabled, count, mass, square, total in self.db.execute("""
                SELECT enabled,n,mass,square,total FROM routing_evidence
                WHERE scope=? AND source=?""", (scope,source)):
            arms[enabled] = (total / mass, mass**2 / square, count)
        n = sum(a[2] for a in arms.values())
        if len(arms) < 2:
            return 0., 0., n
        # Effective support is governed by the less observed alternative.
        effective = 1 / (1 / arms[0][1] + 1 / arms[1][1])
        return arms[1][0] - arms[0][0], effective, n

    def decide(self, frame, scope, central, proposed, source, expert, active, pending=None,
               *, isolated=False):
        """At most one assignment per linked trial. Preserve the planner's RNG."""
        row = dict(central=central, proposed=proposed, source=source, expert=expert,
                   probability=0., advantage=0., evidence=0., changed=False, status='agree')
        if pending and self.db.execute(
                'SELECT 1 FROM routing_trials WHERE decision=? AND observed IS NULL',
                (pending,)).fetchone():
            row['status'] = 'pending'
            return central, row, pending
        if central == proposed:
            return central, row, None
        # The largest contributor to a joint proposal is only a diagnostic.
        # Legacy 'expert/' rows pooled these and cannot support a causal claim.
        arm = 'isolated/'+str(expert) if isolated else source
        diff, support, count = self.evidence(scope, arm)
        precision = 1. + support
        advantage = diff * support / precision
        row.update(advantage=advantage, evidence=precision-1)
        if not active:
            row['status'] = 'shadow'
            return central, row, None
        # Reserve a diminishing share of disagreements for testing both
        # accounts. Keep central control while uncertainty covers zero.
        explore = 1 / (2 + math.sqrt(1 + count))
        trusted = advantage > 1 / math.sqrt(precision)
        probability = 1-explore if trusted else explore
        ident = frame['decision']
        draw = random.Random(identity(['advisory', scope, ident, central, proposed])).random()
        changed = draw < probability
        self.db.execute('INSERT INTO routing_trials VALUES(?,?,?,?,?,?,NULL)',
                        (ident, scope, arm, expert, int(changed), probability))
        row.update(changed=changed, probability=probability,
                   status='trusted' if trusted and changed else 'trial' if changed else 'withheld')
        return proposed if changed else central, row, ident

    def settle(self, ident, outcome):
        row = self.db.execute("""UPDATE routing_trials SET observed=?
            WHERE decision=? AND observed IS NULL
            RETURNING scope,source,expert,enabled,probability""", (outcome, ident)).fetchone()
        if row is None:
            return
        scope, source, expert, enabled, probability = row
        w = 1 / (probability if enabled else 1 - probability)
        self.db.execute("""INSERT INTO routing_evidence VALUES(?,?,?,1,?,?,?)
            ON CONFLICT(scope,source,enabled) DO UPDATE SET
            n=n+1,mass=mass+excluded.mass,square=square+excluded.square,
            total=total+excluded.total""", (scope, source, enabled, w, w*w, w*outcome))

    def explain(self, expert):
        rows = self.db.execute("""SELECT scope,offers,pivotal FROM routing_influence
            WHERE expert=? ORDER BY offers DESC LIMIT 32""", (expert,))
        result = []
        for scope, offers, pivotal in rows:
            diff, support, n = self.evidence(scope, 'isolated/'+str(expert))
            result.append(dict(scope=scope, opportunities=offers, ranking_changes=pivotal,
                               isolated_outcomes=n, support=support,
                               advantage=diff*support/(1+support) if support else None))
        return result

    def summary(self):
        samples, changed = self.db.execute("""SELECT coalesce(sum(n),0),coalesce(sum(n*enabled),0)
            FROM routing_evidence WHERE source NOT LIKE 'expert/%'""").fetchone()
        isolated, = self.db.execute("""SELECT coalesce(sum(n),0) FROM routing_evidence
            WHERE source LIKE 'isolated/%'""").fetchone()
        return dict(settled=samples, redirected=changed, isolated=isolated)

    def rank(self, frame, scope, central, scores, forecasts, allocation, utility,
             active, pending=None, probing=False):
        # Both comparisons share one planner pass, menu, transfer, memories
        # and exploration. Forecast weights cannot directly replace its choice.
        weights = allocation['weights']
        alternatives = {}
        for action, score in scores.items():
            views = forecasts[action]
            delta = {}
            for head in ('immediate', 'completion'):
                view = views[head]
                delta[head] = view['value'] - view['base']
            delta['recall'] = weights['recall'] * (score['recalled'] - score['recall_base'])
            delta['simulation'] = weights['simulation'] * (score['imagined_return'] - score['simple_return'])
            delta['answer'] = score.get('answer_adjustment',0.)
            value = score['value'] + delta['immediate'] + delta['recall'] + delta['simulation'] + delta['answer']
            finish = score['completion'] + delta['completion']/(1 + score['completion_samples'])
            adjusted = utility(value, finish, score['compares_completion'])
            alternatives[action] = (score['score'] + adjusted - score['utility'], delta)
        best = max(alternatives, key=lambda k: alternatives[k][0])
        if probing or alternatives[best][0] <= alternatives[central][0] + 1e-12:
            best = central
        # Omit a direct advisory contribution with all other values held
        # fixed. This measures influence on the ranking, not outcome benefit.
        # The separate isolated arm permits only one direct adjustment to
        # the central scores. No recall or simulation adjustment enters it.
        ordered = sorted(scores, key=lambda a: -scores[a]['score'])
        ranked = sorted(scores, key=lambda a: -alternatives[a][0])
        candidates = []
        for action, (joint, delta) in alternatives.items():
            if len(scores) < 2 or probing:
                break
            entry = scores[action]
            rival = ordered[0] if ordered[0] != action else ordered[1]
            other = ranked[0] if ranked[0] != action else ranked[1]
            for head in ('immediate','completion'):
                view = forecasts[action][head]
                for r in view['offers']:
                    if not r['share']:
                        continue
                    def adjust(immediate, completion):
                        return entry['score'] - entry['utility'] + utility(
                            entry['value'] + immediate,
                            entry['completion'] + completion/(1 + entry['completion_samples']),
                            entry['compares_completion'])
                    omitted = r['without'] - view['value']
                    without = adjust(delta['immediate'] + delta['recall'] + delta['simulation'] + delta['answer']
                                     + (omitted if head == 'immediate' else 0.),
                                     delta['completion'] + (omitted if head == 'completion' else 0.))
                    crosses = (without - alternatives[other][0]) * (joint - alternatives[other][0]) < 0
                    self.db.execute("""INSERT INTO routing_influence VALUES(?,?,1,?)
                        ON CONFLICT(expert,scope) DO UPDATE SET
                        offers=offers+1,pivotal=pivotal+excluded.pivotal""",
                        (r['id'], scope, int(crosses)))
                    direct = r['share']*(r['forecast']-view['base'])
                    alone = adjust(direct if head == 'immediate' else 0.,
                                   direct if head == 'completion' else 0.)
                    margin = alone - scores[rival]['score']
                    contender = action if margin > 0 else rival
                    if contender != central and abs(margin) > 1e-12:
                        candidates.append((abs(margin), r['id'], contender, head))
        if candidates:
            # Rotation and arm assignment use independent draws. Assignment
            # probabilities remain conditional on a nominated disagreement.
            pick = random.Random(identity(['isolate', scope, frame['decision']]))
            if pick.random() < .25:
                _, ident, proposal, head = pick.choice(candidates)
                return self.decide(frame, scope, central, proposal, head, ident,
                                   active, pending, isolated=True)
        # Log the largest difference as a diagnostic. The trial tests the
        # entire proposal, never an isolated causal claim about this expert.
        source = max(alternatives[central][1], key=lambda k:
                     abs(alternatives[best][1][k] - alternatives[central][1][k]))
        offers = [r for a in (central,best) for r in forecasts[a].get(source, {}).get('offers', ())
                  if r['share'] > 0]
        leader = max(offers, key=lambda r:r['share'], default={})
        return self.decide(frame, scope, central, best, source if best != central else '',
                           leader.get('id') if best != central else None, active, pending)
