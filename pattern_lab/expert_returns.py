"""Settle forecasts over observed time even in an uninterrupted stream."""


class ReturnWindows:
    def __init__(self, db, effort):
        self.db = db
        self.effort = effort
        db.executescript("""
            CREATE TABLE IF NOT EXISTS specialist_windows (
                decision INTEGER PRIMARY KEY, parent INTEGER, scope TEXT, horizon INTEGER,
                discount REAL, elapsed REAL, cheap REAL, imagined REAL, work INTEGER,
                reward REAL, terminal INTEGER, settled INTEGER DEFAULT 0);
            CREATE INDEX IF NOT EXISTS specialist_next ON specialist_windows(parent);
            CREATE INDEX IF NOT EXISTS specialist_length ON specialist_windows(horizon DESC);
            CREATE TABLE IF NOT EXISTS inquiry_windows (
                decision INTEGER PRIMARY KEY, context TEXT, probe TEXT,
                blind REAL, informed REAL, target REAL, gain REAL);
            CREATE TABLE IF NOT EXISTS inquiry_returns (
                scope TEXT, context TEXT, probe TEXT, samples INTEGER,
                covariance REAL, energy REAL, recent REAL, gain REAL,
                PRIMARY KEY(scope,context,probe)) WITHOUT ROWID;
            CREATE TABLE IF NOT EXISTS specialist_forecast_results (
                decision INTEGER PRIMARY KEY, steps INTEGER, elapsed REAL, target REAL,
                prediction REAL, simple REAL, gain REAL);
        """)

    def trust(self, scope, context, probe):
        row = self.db.execute("""SELECT samples,covariance,energy,recent FROM inquiry_returns
            WHERE scope=? AND context=? AND probe=?""",(scope,context,probe)).fetchone()
        if not row:
            return None
        samples, covariance, energy, recent = row
        weight = max(0.,min(1.,covariance/(1.+energy))) if recent>0 else 0.
        return dict(weight=weight,support=samples/(samples+4))

    def _settle_inquiry(self, decision, scope, target):
        # Both forecasts include the price of the same first action and
        # elapsed time. No counterfactual action is assigned a real reward.
        row = self.db.execute("""UPDATE inquiry_windows SET target=?,
            gain=(?-blind)*(?-blind)-(?-informed)*(?-informed)
            WHERE decision=? AND target IS NULL
            RETURNING context,probe,blind,informed,gain""", (*([target]*5),decision)).fetchone()
        if row:
            context,probe,blind,informed,gain = row
            delta = informed-blind
            self.db.execute("""INSERT INTO inquiry_returns VALUES (?,?,?,1,?,?,?,?)
                ON CONFLICT(scope,context,probe) DO UPDATE SET samples=samples+1,
                covariance=.98*covariance+excluded.covariance,energy=.98*energy+excluded.energy,
                recent=.75*recent+excluded.recent,gain=gain+excluded.gain""",
                (scope,context,probe,delta*(target-blind),delta**2,gain,gain))

    def issue(self, ident, parent, scope, prediction, timing, discount):
        if ('informed_return' in prediction and
                abs(prediction['informed_return']-prediction['blind_return'])>1e-12):
            self.db.execute('INSERT INTO inquiry_windows VALUES (?,?,?,?,?,NULL,NULL)',
                (ident,prediction['context'],prediction['probe'],prediction['blind_return'],
                 prediction['informed_return']))
        gap, expected = timing.get('gap'), timing.get('expected')
        elapsed = max(1., gap/expected) if expected and gap is not None else 1.
        self.db.execute("""INSERT INTO specialist_windows
            (decision,parent,scope,horizon,discount,elapsed,cheap,imagined,work)
            VALUES (?,?,?,?,?,?,?,?,?)""", (ident, parent, scope, prediction['horizon'], discount,
            elapsed, prediction['simple'], prediction['simulated'], prediction['work']))

    def observe(self, decision, reward, terminal):
        changed = self.db.execute("""UPDATE specialist_windows SET reward=?,terminal=?
            WHERE decision=? AND reward IS NULL""", (reward, bool(terminal), decision)).rowcount
        if not changed:
            return
        # A delayed rating can close several overlapping windows. Follow
        # explicit links only. An intervening reset or another stream breaks
        # the chain even if global decision IDs are adjacent.
        length = self.db.execute('SELECT max(horizon) FROM specialist_windows').fetchone()[0]
        cursor = decision
        for distance in range(length):
            row = self.db.execute("""SELECT parent,scope,horizon,discount,cheap,imagined,work,settled
                FROM specialist_windows WHERE decision=?""", (cursor,)).fetchone()
            if not row:
                break
            parent, scope, horizon, discount, cheap, imagined, work, settled = row
            if not settled and distance < horizon:
                realized = self._return(cursor, horizon, discount)
                if realized:
                    target, steps, elapsed = realized
                    self._settle_inquiry(cursor,scope,target)
                    self.effort.learn(scope, 'simulation', cheap, imagined, target, work)
                    gain = (cheap-target)**2 - (imagined-target)**2
                    self.db.execute('UPDATE specialist_windows SET settled=1 WHERE decision=?', (cursor,))
                    self.db.execute('INSERT INTO specialist_forecast_results VALUES (?,?,?,?,?,?,?)',
                                    (cursor, steps, elapsed, target, imagined, cheap, gain))
            if not parent:
                break
            cursor = parent

    def _return(self, start, horizon, discount):
        step = self.db.execute("""SELECT decision,reward,terminal,elapsed FROM specialist_windows
            WHERE decision=?""", (start,)).fetchone()
        target = elapsed = 0.
        for index in range(horizon):
            if not step or step[1] is None:
                return None
            decision, reward, terminal, gap = step
            if index:
                elapsed += gap
            target += discount**elapsed * reward
            if terminal or index+1 == horizon:
                return target, index+1, elapsed
            step = self.db.execute("""SELECT decision,reward,terminal,elapsed FROM specialist_windows
                WHERE parent=? ORDER BY decision LIMIT 1""", (decision,)).fetchone()

    def retire(self):
        # Follow the resident's ordinary retention boundary. The aggregate
        # benefit per unit of work survives removal of individual receipts.
        first = self.db.execute('SELECT min(id) FROM live_decisions').fetchone()[0]
        if first is not None:
            self.db.execute('DELETE FROM inquiry_windows WHERE decision<?', (first,))
            self.db.execute('DELETE FROM specialist_windows WHERE decision<?', (first,))
            self.db.execute('DELETE FROM specialist_forecast_results WHERE decision<?', (first,))
            self.db.execute('DELETE FROM routing_trials WHERE decision<?', (first,))

    def summary(self):
        n, work, gain = self.db.execute("""SELECT count(*),avg(steps),avg(gain)
            FROM specialist_forecast_results""").fetchone()
        graded, benefit = self.db.execute('SELECT coalesce(sum(samples),0),sum(gain) FROM inquiry_returns').fetchone()
        return dict(scored=n, mean_steps=work, improvement=gain, inquiries=graded,
                    inquiry_gain=benefit/graded if graded else None)
