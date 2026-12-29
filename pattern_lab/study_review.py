"""Prospective comparisons and bounded retention for playground self-study."""
import json
import math


class StudyReview:
    def __init__(self, db):
        self.db = db
        db.executescript("""
            CREATE TABLE IF NOT EXISTS study_review (
                target TEXT PRIMARY KEY, decision INTEGER, plan TEXT);
            CREATE TABLE IF NOT EXISTS study_value (
                source TEXT, horizon TEXT, mass REAL, total REAL, recent REAL,
                PRIMARY KEY(source,horizon)) WITHOUT ROWID;
            CREATE TABLE IF NOT EXISTS study_preference (
                horizon TEXT PRIMARY KEY, mass REAL, total REAL, recent REAL);
        """)
        self.comparisons = []

    def reset(self):
        self.comparisons.clear()
        self.db.execute('DELETE FROM study_review')

    def remember(self, focus, decision):
        # Store the last supported path, never a fabricated outcome.
        if not focus.get('path') or 'probability' not in focus:
            return
        self.db.execute('INSERT OR REPLACE INTO study_review VALUES(?,?,?)',
                        (json.dumps(focus['key']), decision, json.dumps(focus)))
        self.db.execute('''DELETE FROM study_review WHERE target IN
            (SELECT target FROM study_review ORDER BY decision DESC LIMIT -1 OFFSET 12)''')

    def forget(self, key):
        self.db.execute('DELETE FROM study_review WHERE target=?', (json.dumps(list(key)),))

    def reconsider(self, graph, candidates, site, evaluate, alternatives):
        """Replay old plans against revised transitions. Reopen only on new evidence."""
        revised = {}
        for raw, in self.db.execute('SELECT plan FROM study_review ORDER BY decision DESC'):
            plan = json.loads(raw)
            target = tuple(plan['key'])
            if target not in candidates:
                continue
            destination, control = target
            # Keep hypothetical terminal flags out of the shared graph.
            model = dict(graph)
            model[destination] = dict(graph[destination])
            model[destination][control] = dict(terminal=1., outcomes={})
            path = tuple(plan['path'])
            probability = evaluate(model, plan['start'], path)
            best = max((evaluate(model, plan['start'], p), -len(p), p)
                       for p in alternatives(path))
            # A new way back, a changed estimate or a supported shortcut
            # warrants another look. Time alone creates no evidence.
            if (plan.get('blocked') or not math.isclose(probability, plan['probability'])
                    or best[0] > probability or site == destination and plan['start'] != site):
                revised[target] = (plan, best[2] if site == plan['start'] else ())
            else:
                candidates.pop(target)
        return revised

    def compare(self, rows, decision, scope, forecast):
        """Freeze comparisons before feedback, keeping the forecasting method fixed.

        Remove examples from each source in turn. For transfer comparisons
        only remove observations made under another assignment or in free play.
        No estimate is scored without a remaining comparison sample.
        """
        self.comparisons = []
        if not rows:
            return
        full = forecast(rows)
        cache = {}
        for source in ('pursuit', 'explore', 'assigned'):
            for horizon in ('recent', 'distant', 'transfer'):
                def omit(row):
                    if row.get('source') != source:
                        return False
                    if horizon == 'transfer':
                        return row['scope'] != scope
                    age = decision - row['ordinal']
                    return age >= 16 if horizon == 'distant' else age < 16
                reduced = [row for row in rows if not omit(row)]
                if 0 < len(reduced) < len(rows):
                    sample = tuple(row['rank'] for row in reduced)
                    if sample not in cache:
                        cache[sample] = forecast(reduced)
                    self.comparisons.append((source, horizon, full, cache[sample]))

    def settle(self, token, loss):
        if not self.comparisons:
            return
        share = 1/len(self.comparisons)
        gains = {}
        for source, horizon, full, reduced in self.comparisons:
            gain = loss(reduced, token) - loss(full, token)
            gains[source, horizon] = gain
            self.db.execute("""INSERT INTO study_value VALUES(?,?,?,?,?)
                ON CONFLICT(source,horizon) DO UPDATE SET mass=mass+excluded.mass,
                total=total+excluded.total,recent=recent*(1-?)+excluded.recent""",
                (source, horizon, share, share*gain, .05*share*gain, .05*share))
        # Compare omission losses on the same outcome. Unpaired observations
        # inform the descriptive report but cannot shift the planner.
        paired = {h: gains['pursuit', h] - gains['explore', h]
                  for h in ('recent', 'distant', 'transfer')
                  if ('pursuit', h) in gains and ('explore', h) in gains}
        for horizon, difference in paired.items():
            weight = 1/len(paired)
            rate = 1 - .95**weight
            self.db.execute("""INSERT INTO study_preference VALUES(?,?,?,?)
                ON CONFLICT(horizon) DO UPDATE SET mass=mass+excluded.mass,
                total=total+excluded.total,recent=recent*(1-?)+excluded.recent""",
                (horizon, weight, weight*difference, rate*difference, rate))
        self.comparisons.clear()

    def evidence(self):
        return {source + '/' + horizon: [mass, total/mass, recent]
                for source,horizon,mass,total,recent in self.db.execute(
                    'SELECT source,horizon,mass,total,recent FROM study_value WHERE mass>0')}

    def preference(self):
        # No prior preference. Require paired coverage and agreement
        # between recent and lifetime differences before changing priorities.
        differences = []
        for total, recent in self.db.execute(
                'SELECT total/mass,recent FROM study_preference WHERE mass>=3 ORDER BY horizon'):
            if total*recent > 0:
                differences.append(math.copysign(min(abs(total), abs(recent)), total))
        return math.tanh(sum(differences)/max(1, len(differences)))
