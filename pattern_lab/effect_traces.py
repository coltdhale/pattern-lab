"""Prospective effects conditioned on earlier actions at an observed location.

A physical effect can arrive after many intervening choices. The only inputs
here are the learner's observation, chosen action and actual visible effect.
No environment clock, site identifier, task label or reward is required.
"""
import json
import math

from .live_features import identity


def effect_cues(effect):
    """Project a visible result into reusable event and argument detectors.

    Slots share evidence across effects with the same shape. Opaque digests
    prevent a string supplied by the world from injecting other cue types.
    """
    if effect is None:
        return []
    fields = effect if isinstance(effect,list) else [effect]
    if not fields:
        return []
    family = identity([fields[0],len(fields)])[:24]
    return ['effect/event/'+family, 'effect/result/'+identity(effect)] + [
        f'effect/slot/{family}/{i}/'+identity(value)[:24]
        for i,value in enumerate(fields[1:9],1)]


class EffectTraces:
    def __init__(self, db):
        self.db = db
        db.executescript("""
            CREATE TABLE IF NOT EXISTS effect_history (
                decision INTEGER PRIMARY KEY, stream TEXT, anchor TEXT, action TEXT,
                tick INTEGER, forecast TEXT, observed TEXT);
            CREATE INDEX IF NOT EXISTS effect_recent ON effect_history(stream,anchor,decision DESC);
            CREATE INDEX IF NOT EXISTS effect_stream ON effect_history(stream,decision DESC);
            CREATE INDEX IF NOT EXISTS effect_old ON effect_history(tick);
            CREATE TABLE IF NOT EXISTS effect_counts (
                action TEXT, cue TEXT, signal TEXT, mass REAL, last INTEGER,
                PRIMARY KEY(action,cue,signal)) WITHOUT ROWID;
            CREATE INDEX IF NOT EXISTS effect_lead ON effect_counts(action,cue,mass DESC);
            CREATE TABLE IF NOT EXISTS effect_quality (
                action TEXT, cue TEXT, mass REAL, gain REAL, last INTEGER,
                PRIMARY KEY(action,cue)) WITHOUT ROWID;
            CREATE TABLE IF NOT EXISTS effect_totals (
                stream TEXT PRIMARY KEY, forecasts INTEGER, matches INTEGER);
        """)

    def forecast(self, item, anchor):
        """Save one distribution mode per hypothesis before the current effect."""
        stream, tick = item['stream'], item['tick']
        base = identity([stream, anchor])
        # Logarithmic delays cover short and long dependencies without
        # fragmenting all observations by the exact number of elapsed ticks.
        eligible = {}
        for decision, action, then in self.db.execute("""
                SELECT decision,action,tick FROM effect_history
                WHERE stream=? AND anchor=? AND observed IS NOT NULL
                ORDER BY decision DESC LIMIT 24""", (stream, anchor)):
            age = max(1, tick - then)
            cue = identity([base, action, age.bit_length()])
            eligible.setdefault(cue, (decision, 1 / math.sqrt(age)))
        # Every effect has one unit of eligibility across its antecedents.
        normalizer = sum(w for _, w in eligible.values()) or 1.
        cues = [('', 0, 1.)] + [(cue, parent, w / normalizer)
                                 for cue, (parent, w) in eligible.items()]
        result = {}
        for action in item['actions']:
            rows = []
            for key, parent, weight in cues:
                cue = key or base
                row = self.db.execute("""SELECT q.mass,q.gain,c.signal,c.mass
                    FROM effect_quality q JOIN effect_counts c
                    ON c.action=q.action AND c.cue=q.cue
                    WHERE q.action=? AND q.cue=? ORDER BY c.mass DESC,c.signal LIMIT 1""",
                    (action, cue)).fetchone()
                n, gain, signal, hits = row or (0., 0., None, 0.)
                rows.append(dict(cue=cue, parent=parent, weight=weight,
                                 signal=signal, support=n, probability=hits/(1+n),
                                 merit=gain/(1+n)))
            # A lagged context must have improved on the shorter predictor on
            # earlier real observations. Competing contexts share one vote.
            lead = max(rows, key=lambda r: r['merit'] if r['support'] >= 2 else 0.)
            result[action] = dict(rows=rows, signal=lead['signal'], support=lead['support'],
                                  probability=lead['probability'], parent=lead['parent'])
        return result

    def repetition(self, stream, anchor):
        """Return reversible pressure for repeated, identical local outcomes.

        Count across interleaved actions, including short cycles. New results
        break a streak. Age out stale evidence by stream rather than wall time.
        """
        recent = self.db.execute("""SELECT anchor,action,observed FROM effect_history
            WHERE stream=? AND observed IS NOT NULL ORDER BY decision DESC LIMIT 24""",
                                 (stream,))
        last, counts, closed = {}, {}, set()
        for age, (site, action, result) in enumerate(recent):
            if site != anchor or action in closed:
                continue
            expected, _ = last.setdefault(action, (result, age))
            if expected != result:
                closed.add(action)
                continue
            counts[action] = counts.get(action, 0)+1
        return {a: (1-2/n)/(1+last[a][1]/4) for a,n in counts.items() if n>2}

    def issue(self, item, anchor, action, forecast):
        tick = item['tick']
        self.db.execute('INSERT INTO effect_history VALUES (?,?,?,?,?,?,NULL)',
                        (item['id'], item['stream'], anchor, action, tick, json.dumps(forecast)))
        self.db.execute('DELETE FROM effect_history WHERE tick<?', (tick-4096,))
        if tick % 256 == 0:
            # Discard only stale low-support contexts together with their
            # histograms. The lifetime accuracy counters survive retirement.
            self.db.execute("""DELETE FROM effect_counts WHERE (action,cue) IN (
                SELECT action,cue FROM effect_quality WHERE last<? AND mass<2 LIMIT 256)""",
                            (tick-4096,))
            self.db.execute("""DELETE FROM effect_quality WHERE last<? AND mass<2
                AND NOT EXISTS (SELECT 1 FROM effect_counts c WHERE c.cue=effect_quality.cue
                    AND c.action=effect_quality.action)""", (tick-4096,))

    def effect(self, decision, effect):
        signal = identity(effect)
        row = self.db.execute("""UPDATE effect_history SET observed=?
            WHERE decision=? AND observed IS NULL RETURNING stream,action,forecast,tick""",
                              (signal, decision)).fetchone()
        if not row:
            return []
        stream, action, raw, tick = row
        forecast = json.loads(raw)
        base = forecast['rows'][0]
        for offer in forecast['rows']:
            # Compare against the same subsequent effect. No retroactive
            # confidence updates from the observed history or DREAM.
            gain = 0.
            if offer['signal'] and base['signal']:
                gain = int(signal == offer['signal']) - int(signal == base['signal'])
            cue, mass = offer['cue'], offer['weight']
            self.db.execute("""INSERT INTO effect_counts VALUES (?,?,?,?,?)
                ON CONFLICT(action,cue,signal) DO UPDATE SET
                mass=mass+excluded.mass,last=excluded.last""",
                            (action, cue, signal, mass, tick))
            self.db.execute("""INSERT INTO effect_quality VALUES (?,?,?,?,?)
                ON CONFLICT(action,cue) DO UPDATE SET mass=mass+excluded.mass,
                gain=.98*gain+excluded.gain,last=excluded.last""",
                            (action, cue, mass, mass*gain, tick))
        if forecast['signal']:
            self.db.execute("""INSERT INTO effect_totals VALUES (?,1,?)
                ON CONFLICT(stream) DO UPDATE SET forecasts=forecasts+1,
                matches=matches+excluded.matches""", (stream, int(signal == forecast['signal'])))
        # The full forecast is needed only until its unique settlement.
        self.db.execute('UPDATE effect_history SET forecast=NULL WHERE decision=?', (decision,))
        return effect_cues(effect)
