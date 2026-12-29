"""Use answers from a preceding decision before choosing the next control."""
from .expert_learning import bounded


class InquiryPolicy:
    def __init__(self, db):
        self.db = db
        db.executescript("""
            CREATE TABLE IF NOT EXISTS inquiry_trust (
                scope TEXT, context TEXT, probe TEXT, samples INTEGER,
                covariance REAL, energy REAL, gain REAL, recent REAL,
                applied INTEGER, improvement REAL,
                PRIMARY KEY(scope,context,probe)) WITHOUT ROWID;
            CREATE TABLE IF NOT EXISTS inquiry_results (
                decision INTEGER PRIMARY KEY, origin INTEGER, scope TEXT,
                context TEXT, probe TEXT, action TEXT, answer TEXT,
                blind REAL, informed REAL, baseline REAL, share REAL,
                target REAL, benefit REAL);
            CREATE INDEX IF NOT EXISTS inquiry_origin ON inquiry_results(origin);
        """)

    def evidence(self, scope, context, probe):
        row = self.db.execute("""SELECT samples,covariance,energy,gain,recent
            FROM inquiry_trust WHERE scope=? AND context=? AND probe=?""",
            (scope,context,probe)).fetchone()
        if not row:
            return 0, 0., 0.
        n, covariance, energy, gain, recent = row
        share = 0.
        if n>=2 and recent>0 and gain>0:
            share = min(1., max(0.,covariance/(1.+energy)))
        return n, share, gain

    def resolve(self, scope, situation, plan, forecasts, allocation):
        """Resolve a saved prediction using the actual next observation.

        Both recommendations are restricted to controls that still exist.
        Keep the central ranking unchanged. Only the observer's advisory
        ranking can incorporate the adjustment.
        """
        old = situation.get('previous')
        if not old or not old['blind']:
            return {}
        cue = old.get('question')
        label = situation['observation']
        if cue:
            label = 'yes' if cue in situation['signals'] else 'no'
        observed = old['conditional'].get(label)
        if not observed:
            return {}
        common = sorted(set(plan).intersection(old['blind'], observed))
        if len(common)<2:
            return {}
        if all(abs(observed[a]-old['blind'][a])<=1e-12 for a in common):
            return {}
        before = max(common,key=old['blind'].get)
        after = max(common,key=observed.get)
        changed = observed[after] > observed[before]+1e-12
        _, share, _ = self.evidence(scope,old['context'],old['action'])
        results = {}
        for action in common:
            entry, view = plan[action], forecasts[action]['immediate']
            recall = allocation['weights']['recall']*(entry['recalled']-entry['recall_base'])
            # The observation may already have improved the ordinary
            # estimate. Learn only the residual benefit over that estimate.
            baseline = bounded(entry['immediate'] + recall + view['value']-view['base'])
            # Agreement with a blind prediction conveys no new information.
            weight = share if abs(observed[action]-old['blind'][action])>1e-12 else 0.
            adjustment = weight*(observed[action]-baseline)
            entry['answer_adjustment'] = adjustment
            results[action] = dict(
                origin=old.get('decision'), context=old['context'], question=old['action'],
                cue=cue, observed=label, action=action, blind=old['blind'][action],
                informed=observed[action], baseline=baseline, share=weight,
                adjustment=adjustment, before=before, after=after, changed=changed,
                trace=old.get('trace'))
        return results

    def learn(self, scope, decision, answer, target):
        """Only the chosen control's real feedback trains this regression."""
        if abs(answer['informed']-answer['blind'])<=1e-12:
            return
        baseline = answer['baseline']
        difference = answer['informed']-baseline
        loss = (target-baseline)**2
        # Require improvement over both the pre-answer prediction and the
        # current planner so ordinary recall cannot masquerade as inquiry.
        gain = min(loss,(target-answer['blind'])**2)-(target-answer['informed'])**2
        benefit = loss-(target-baseline-answer['adjustment'])**2
        key = scope,answer['context'],answer['question']
        inserted = self.db.execute("""INSERT OR IGNORE INTO inquiry_results
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (decision,answer['origin'],*key,answer['action'],answer['observed'],
             answer['blind'],answer['informed'],baseline,answer['share'],target,benefit)).rowcount
        if not inserted:
            return
        self.db.execute("""INSERT INTO inquiry_trust VALUES (?,?,?,1,?,?,?,?,?,?)
            ON CONFLICT(scope,context,probe) DO UPDATE SET
            samples=samples+1, covariance=.98*covariance+excluded.covariance,
            energy=.98*energy+excluded.energy, gain=.98*gain+excluded.gain,
            recent=.75*recent+excluded.recent, applied=applied+excluded.applied,
            improvement=improvement+excluded.improvement""",
            (*key,difference*(target-baseline),difference**2,gain,gain,
             int(bool(answer['adjustment'])),benefit))
        self.db.execute("""DELETE FROM inquiry_results WHERE decision <=
            (SELECT decision FROM inquiry_results ORDER BY decision DESC LIMIT 1 OFFSET 2048)""")

    def summary(self):
        groups,samples,adjusted,gain = self.db.execute("""SELECT count(*),
            coalesce(sum(samples),0),coalesce(sum(applied),0),coalesce(sum(improvement),0)
            FROM inquiry_trust""").fetchone()
        return dict(contexts=groups,scored=samples,adjusted=adjusted,
                    gain_per_adjustment=gain/adjusted if adjusted else None)
