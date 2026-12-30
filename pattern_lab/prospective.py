"""Compare continuations using only completed, observed playground sequences."""
import json
import math
from collections import defaultdict

class Prospective:
    horizon = 8

    def __init__(self, db):
        self.db = db
        db.executescript("""
            CREATE TABLE IF NOT EXISTS prospective_steps (
                decision INTEGER PRIMARY KEY, scope TEXT, site TEXT, action TEXT,
                menu TEXT, effect TEXT, reward REAL, forecast TEXT);
            CREATE TABLE IF NOT EXISTS prospective_quality (
                scope TEXT PRIMARY KEY, trials INTEGER, gain REAL, recent REAL);
        """)
        self.pending = None

    def reset(self):
        self.pending = None
        self.db.execute('DELETE FROM prospective_steps')

    def prepare(self, scope, site, forecasts, active):
        """A later menu tells us which opportunities survived a first move.

        Alternatives include recorded stays, excursions followed by a return,
        and actions that were possible immediately but delayed in practice.
        Each forecast targets the same discounted mean of subsequent feedback.
        """
        self.scope, self.site, self.active = scope, site, active
        self.menu = sorted(forecasts)
        rows = self.db.execute("""SELECT site,action,effect FROM prospective_steps
            WHERE scope=? ORDER BY decision DESC LIMIT 512""", (scope,))
        episodes = defaultdict(list)
        for origin, action, effect in rows:
            episode = json.loads(effect)
            if 'value' in episode:
                episodes[action].append((origin, episode))
        # Value a menu through the best supported continuation available
        # there, including the option to regain access on a later visit.
        values = {a: sum(row['value'] for _,row in samples)/(1+len(samples))
                  for a,samples in episodes.items() if len(samples) >= 2}
        def option_value(menu):
            return max((values[a] for a in menu if a in values), default=0.)
        trials, gain, recent = self.db.execute(
            'SELECT trials,gain,recent FROM prospective_quality WHERE scope=?', (scope,)
        ).fetchone() or (0, 0., 0.)
        self.trust = min(.25, math.sqrt(max(0., min(gain/(trials+1), recent)))) if trials >= 8 else 0.
        self.views = {}
        for action, (distribution, numeric) in forecasts.items():
            fields = {i:(mean, weight) for i,mean,weight in numeric}
            base = weighted = mass = opened = lost = option = 0.
            modes = defaultdict(list)
            for origin, event in episodes[action]:
                actual = event['actual']
                similarity = distribution.get(event['token'], 0.)
                if fields and isinstance(actual, list):
                    matches = [p/(1+abs(actual[i]-mean)) for i,(mean,p) in fields.items()
                               if i < len(actual) and type(actual[i]) in (int, float)]
                    if matches:
                        similarity += sum(matches)/len(matches)
                weight = (1+similarity)**2 * (2 if origin == site else 1)
                base += event['value']
                weighted += weight * event['value']
                mass += weight
                opened += weight * event['opened']
                lost += weight * event['lost']
                option += weight * (option_value(event['next']) - option_value(event['before']))
                modes[event['mode']].append((weight, event['value']))
            count = len(episodes[action])
            estimate = (weighted + .5*option)/(mass or 1)
            self.views[action] = dict(base=base/max(1,count), estimate=max(-1., min(1.,estimate)),
                support=count, opened=opened/(mass or 1), lost=lost/(mass or 1),
                paths={mode:sum(w*v for w,v in values)/sum(w for w,_ in values)
                       for mode,values in modes.items()})
        # Compare the expected continuation against the best supported
        # alternative. Menu size alone has no intrinsic value.
        for action, view in self.views.items():
            others = [other['estimate'] for key,other in self.views.items()
                      if key != action and other['support'] >= 2]
            view['gap'] = view['estimate']-max(others) if others and view['support'] >= 2 else 0.

    def adjust(self, scores):
        if not self.active or not self.trust:
            return
        for action, view in self.views.items():
            # Adjust only the part explained by the predicted consequence.
            # Preserve task rewards and all controls, including inaction.
            contribution = view['estimate']-view['base']
            if contribution * view['gap'] > 0:
                scores[action]['score'] += self.trust * math.copysign(
                    min(abs(contribution), abs(view['gap'])), contribution)

    def commit(self, decision, action):
        view = self.views[action]
        self.pending = (decision, action, json.dumps(view))
        return dict(options=len(self.views), support=view['support'], trust=self.trust,
                    future=view['estimate'], gap=view['gap'], opened=view['opened'],
                    lost=view['lost'], paths=view['paths'])

    def observe(self, decision, effect, reward, terminal):
        if not self.pending or self.pending[0] != decision:
            return
        _, action, forecast = self.pending
        self.pending = None
        data = dict(actual=effect, token=json.dumps(effect, separators=(',', ':')))
        self.db.execute('INSERT INTO prospective_steps VALUES(?,?,?,?,?,?,?,?)',
                        (decision,self.scope,self.site,action,json.dumps(self.menu),
                         json.dumps(data),reward,forecast))
        rows = self.db.execute("""SELECT decision,scope,site,action,menu,effect,reward,forecast
            FROM prospective_steps ORDER BY decision DESC LIMIT ?""",(self.horizon+1,)).fetchall()
        # Do not join observations across a task boundary or terminal.
        trail = []
        for row in rows:
            if row[1] != self.scope or json.loads(row[5]).get('terminal') and trail:
                break
            trail.append(row)
        if terminal:
            data['terminal'] = True
            self.db.execute('UPDATE prospective_steps SET effect=? WHERE decision=?',
                            (json.dumps(data),decision))
        # With a fixed eight-step wait, short tasks never contributed a
        # single outcome. Close all outstanding windows on a real terminal.
        # They share one new observation, hence at most one trust update.
        if terminal or len(trail) > self.horizon:
            ordered = list(reversed(trail))
            count = len(ordered)-1 if terminal else 1
            gains = [self._grade(ordered[i:]) for i in range(count)]
            supported = [g for g in gains if g is not None]
            if supported:
                gain = sum(supported)/len(supported)
                self.db.execute("""INSERT INTO prospective_quality VALUES(?,1,?,?)
                    ON CONFLICT(scope) DO UPDATE SET trials=trials+1,gain=gain+excluded.gain,
                    recent=.95*recent+excluded.recent""", (self.scope,gain,.05*gain))
        self.db.execute('DELETE FROM prospective_steps WHERE decision <= (SELECT decision FROM prospective_steps ORDER BY decision DESC LIMIT 1 OFFSET 2048)')

    def _grade(self, trail):
        decision, scope, site, action, menu, raw, _, forecast = trail[0]
        event = json.loads(raw)
        future = trail[1:]
        weights = [.9**i for i in range(len(future))]
        value = sum(w*row[6] for w,row in zip(weights, future))/sum(weights)
        before, after = set(json.loads(menu)), set(json.loads(future[0][4]))
        revisit = next((i for i,row in enumerate(future) if row[2] == site), None)
        mode = 'away' if revisit is None else 'stay' if revisit == 0 else 'return'
        available = set(after)
        if mode == 'return':
            available.update(json.loads(future[revisit][4]))
        event.update(value=value, steps=len(future), mode=mode, before=sorted(before), next=sorted(available),
                     opened=len(available-before), lost=len(before-available))
        self.db.execute('UPDATE prospective_steps SET effect=? WHERE decision=?',
                        (json.dumps(event),decision))
        view = json.loads(forecast)
        if view['support'] >= 2:
            return (view['base']-value)**2 - (view['estimate']-value)**2
