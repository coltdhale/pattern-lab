"""Learn recurring changes after controls without assigning any change a value."""
import json

from .live_features import Firing, identity
from .self_study import SelfStudy


HORIZONS = (1, 4, 16, 64)


class DelayedRecall:
    """A physical stream can continue across multiple tasks and checkpoints.

    Forecast the difference from the starting reading. Compare with both
    persistence and a forecast that knows the initial reading but not the
    chosen action. Only actual observations can settle a forecast.
    """

    def __init__(self, db):
        self.db = db
        self.study = SelfStudy(db)
        db.executescript("""
            CREATE TABLE IF NOT EXISTS delayed_change (
                cue TEXT, action TEXT, lag INTEGER, count INTEGER, total REAL,
                relative REAL, persistence REAL, last INTEGER,
                PRIMARY KEY(cue,action,lag)) WITHOUT ROWID;
            CREATE INDEX IF NOT EXISTS delayed_age ON delayed_change(last);
            CREATE TABLE IF NOT EXISTS delayed_pending (
                stream TEXT PRIMARY KEY, body TEXT);
            CREATE TABLE IF NOT EXISTS delayed_quality (
                lag INTEGER PRIMARY KEY, count INTEGER, relative REAL, persistence REAL);
        """)
        self.history = {}
        self.mode = 'off'
        self.last = {}
        self.pursuit = {}
        db.execute('CREATE TABLE IF NOT EXISTS delayed_pursuit (stream TEXT PRIMARY KEY, body TEXT)')
        for stream, raw in db.execute('SELECT stream,body FROM delayed_pursuit'):
            self.pursuit[stream] = json.loads(raw)

    def reset(self, stream):
        self.study.reset()
        self.history.pop(stream, None)
        self.pursuit.pop(stream, None)
        self.db.execute('DELETE FROM delayed_pursuit WHERE stream=?', (stream,))
        self.db.execute('DELETE FROM delayed_pending WHERE stream=?', (stream,))

    def save(self):
        self.db.execute('DELETE FROM delayed_pursuit')
        self.db.executemany('INSERT INTO delayed_pursuit VALUES (?,?)',
                            ((stream, json.dumps(plan)) for stream, plan in self.pursuit.items()))
        for stream, rows in self.history.items():
            self.db.execute('INSERT OR REPLACE INTO delayed_pending VALUES (?,?)',
                            (stream, json.dumps(rows)))

    @staticmethod
    def keys(stream, values):
        return [identity([stream, len(values), i, min(7, int(value*8))])
                for i, value in enumerate(values)]

    def observe(self, item):
        stream = item['stream']
        values = item.get('sensors') or []
        if item.get('reset_context'):
            self.reset(stream)
        if stream not in self.history:
            row = self.db.execute('SELECT body FROM delayed_pending WHERE stream=?', (stream,)).fetchone()
            self.history[stream] = json.loads(row[0]) if row else []
        history = self.history[stream]
        if history and len(history[-1]['start']) != len(values):
            self.study.reset()
            history.clear()
            self.pursuit.pop(stream, None)
        learned = []
        for lag in HORIZONS:
            if len(history) < lag:
                break
            prior = history[-lag]
            for i, cue in enumerate(prior['keys']):
                blind, estimate = prior['predictions'][str(lag)][i]
                delta = values[i] - prior['start'][i]
                loss = (delta-estimate)**2
                relative, persistence = (delta-blind)**2-loss, delta**2-loss
                for control in ('', prior['action']):
                    self.db.execute("""INSERT INTO delayed_change VALUES(?,?,?,1,?,?,?,?)
                        ON CONFLICT(cue,action,lag) DO UPDATE SET count=count+1,
                        total=total+excluded.total,relative=.95*relative+excluded.relative,
                        persistence=.95*persistence+excluded.persistence,last=excluded.last""",
                        (cue, control, lag, delta, relative, persistence, item['tick']))
                self.db.execute("""INSERT INTO delayed_quality VALUES(?,1,?,?)
                    ON CONFLICT(lag) DO UPDATE SET count=count+1,
                    relative=relative+excluded.relative,persistence=persistence+excluded.persistence""",
                    (lag, relative, persistence))
                # A confirmed association can be composed with other
                # observations. Neither sign is inherently preferable.
                if relative > 0 and persistence > 0 and prior['supported'][str(lag)][i]:
                    key = identity([cue, prior['action'], lag, delta > 0])
                    learned.append((min(relative, persistence), key))
        # Recall a learned relationship when its conditions recur. Keep
        # opportunities distinct from the evidence of a realized change.
        recalled = []
        marks = ','.join('?' for _ in item['actions'])
        for cue in self.keys(stream, values):
            for action, lag, total, gain, stable in self.db.execute(
                    f'''SELECT action,lag,total,relative,persistence FROM delayed_change
                        WHERE cue=? AND count>=3 AND relative>0 AND persistence>0
                        AND action IN ({marks})''', (cue, *item['actions'])):
                key = identity([cue, action, lag, total > 0])
                recalled.append((min(gain, stable), key))
        self.last = dict(confirmed=len(learned), available=len(history), recalled=len(recalled))
        return ([Firing('change/'+key, 'physical') for _, key in sorted(learned, reverse=True)[:4]],
                ['prospect/'+key for _, key in sorted(recalled, reverse=True)[:4]])

    def issue(self, item, action):
        stream, values = item['stream'], item['sensors']
        # Same partition on every channel. Never condition on hidden fields,
        # inferred reminders, task outcomes or a privileged sensor index.
        keys = self.keys(stream, values)
        predictions, supported = {}, {}
        marks = ','.join('?' for _ in keys)
        models = {(cue, control, lag): (n, total, relative, persistence)
                  for cue, control, lag, n, total, relative, persistence in self.db.execute(
                      f"""SELECT cue,action,lag,count,total,relative,persistence FROM delayed_change
                      WHERE cue IN ({marks}) AND action IN ('',?)""", (*keys, action))}
        for lag in HORIZONS:
            pairs, flags = [], []
            for i, cue in enumerate(keys):
                count, total, _, _ = models.get((cue, '', lag), (0, 0., 0., 0.))
                blind = total/(count+1)
                n, amount, gain, stable = models.get((cue, action, lag), (0, 0., 0., 0.))
                estimate = (amount+blind)/(n+1)
                pairs.append([max(-values[i], min(1-values[i], v)) for v in (blind, estimate)])
                flags.append(n >= 3 and min(gain, stable) > 0)
            predictions[str(lag)], supported[str(lag)] = pairs, flags
        history = self.history[stream]
        history.append(dict(start=values, action=action, keys=keys, predictions=predictions,
                            supported=supported, decision=item['id']))
        del history[:-max(HORIZONS)]
        if item['tick'] % 64 == 0:
            self.db.execute('DELETE FROM delayed_change WHERE last<?', (item['tick']-8192,))

    def track(self, item, action, chosen, state, matches, budget):
        # Record only objectives attached to the executed action. A forecast
        # cannot certify that a destination was reached or that work succeeded.
        stream = item['stream']
        prior = self.pursuit.pop(stream, None)
        status = 'idle'
        objective = chosen.get('objective') if not item.get('goal') else None
        if prior:
            if item.get('goal'):
                status = 'interrupted'
            elif prior['state'] == state and action == prior['action']:
                status = 'attempted'
            elif prior['remaining'] <= 1:
                status = 'expired'
            elif objective and prior['action'] == objective['action'] and (
                    prior['state'] == objective['state'] or
                    prior['state'] in matches and objective['state'] == state):
                status = 'continued'
            else:
                status = 'reconsidered'
        if objective and status not in ('attempted', 'expired'):
            if not prior:
                status = 'started'
            remaining = prior['remaining']-1 if status == 'continued' else budget
            self.pursuit[stream] = dict(state=objective['state'], action=objective['action'],
                                       remaining=remaining)
        self.last['objective'] = status

    def summary(self):
        return dict(mode=self.mode, **self.last, horizons=[
            dict(steps=lag, comparisons=n, gain=relative/n, persistence=stable/n)
            for lag, n, relative, stable in self.db.execute('SELECT * FROM delayed_quality ORDER BY lag')])
