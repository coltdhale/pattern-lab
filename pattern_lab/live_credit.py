"""Decision-time credit. Delayed replies must not redefine the trajectory."""


def add_clock(db, table):
    # Existing rows start together immediately before the first new decision.
    if not any(row[1] == 'tick' for row in db.execute(f'PRAGMA table_info({table})')):
        db.execute(f'ALTER TABLE {table} ADD COLUMN tick INTEGER NOT NULL DEFAULT 0')


def credit(db, table, key, values, tick, decay=.95):
    """Exponentially discounted sums, anchored to the newest *decision* in a row.

    Names originate in the fixed schema. All observation data is bound separately.
    An older observation adds its already-discounted contribution. A newer one
    moves the existing sum forward in time. Both orders give the same result.
    """
    fields = [*key, *values, 'tick']
    where = ' AND '.join(f'{name}=?' for name in key)
    row = db.execute(f"SELECT tick FROM {table} WHERE {where}", tuple(key.values())).fetchone()
    last = row[0] if row else tick
    old = decay ** max(0, tick - last)
    new = decay ** max(0, last - tick)
    updates = ','.join(f'{name}={name}*?+excluded.{name}' for name in values)
    db.execute(f"""INSERT INTO {table} ({','.join(fields)}) VALUES ({','.join('?' for _ in fields)})
        ON CONFLICT({','.join(key)}) DO UPDATE SET {updates},tick=excluded.tick""",
               (*key.values(), *(v * new for v in values.values()), max(tick, last),
                *([old] * len(values))))


class SkillCredit:
    """One revisable vote per actual start/end pair, independent of reply order."""

    def __init__(self, db, budget, discount):
        self.db = db
        self.budget = budget
        self.discount = discount
        db.executescript("""
            CREATE TABLE IF NOT EXISTS live_skill_votes (
                endpoint INTEGER, start INTEGER, skill INTEGER, vote INTEGER,
                PRIMARY KEY(endpoint,start));
            CREATE TABLE IF NOT EXISTS live_provisional_failures (
                decision INTEGER PRIMARY KEY, skill INTEGER NOT NULL);
            CREATE INDEX IF NOT EXISTS live_votes_by_start ON live_skill_votes(start);
            CREATE INDEX IF NOT EXISTS live_votes_by_skill ON live_skill_votes(skill,endpoint,start);
        """)

    def penalize(self, decision, skill):
        """Track negative individual ratings until an episode takes ownership."""
        changed = self.db.execute("""UPDATE live_skills SET failures=failures+1
            WHERE id=? AND child=0""", (skill,)).rowcount
        if changed:
            self.db.execute('INSERT INTO live_provisional_failures VALUES (?,?)', (decision, skill))

    def undo_provisional(self, decision):
        row = self.db.execute('SELECT skill FROM live_provisional_failures WHERE decision=?',
                              (decision,)).fetchone()
        if row:
            self.db.execute('UPDATE live_skills SET failures=failures-1 WHERE id=? AND failures>0', row)
            self.db.execute('DELETE FROM live_provisional_failures WHERE decision=?', (decision,))

    def _record(self, scope, endpoint, create, limit, *, start=None, following=None, vote=0):
        ident, child, successor = start or endpoint, 0, ''
        if following is not None:
            tail = self.db.execute("""SELECT v.skill,d.state FROM live_skill_votes v
                JOIN live_decisions d ON d.id=v.start WHERE v.endpoint=? AND v.start=?""",
                (endpoint, following)).fetchone()
            if not tail:
                # A failed path stopped matching before this chunk began.
                return None
            child, successor = tail
        for _ in range(limit):
            if ident is None:
                break
            state, action, parent = self.db.execute(
                'SELECT state,action,parent FROM live_decisions WHERE id=?', (ident,)).fetchone()
            key = scope, state, action, successor, child
            if create:
                self.db.execute("""INSERT OR IGNORE INTO live_skills
                    (scope,state,action,successor,child,successes,failures) VALUES (?,?,?,?,?,0,0)""", key)
            row = self.db.execute("""SELECT id FROM live_skills
                WHERE scope=? AND state=? AND action=? AND successor=? AND child=?""", key).fetchone()
            if not row:
                # A failure can weaken a previously learned path only as far
                # as that path was actually followed.
                break
            child = row[0]
            self.db.execute('INSERT INTO live_skill_votes VALUES (?,?,?,?)', (endpoint, ident, child, vote))
            if vote:
                self.db.execute("""UPDATE live_skills SET successes=successes+?,failures=failures+?
                    WHERE id=?""", (int(vote > 0), int(vote < 0), child))
            ident, successor = parent, state
        return child

    def complete(self, scope, endpoint, outcome, start, following, count):
        """Extend the existing skill chain for a newly credited chunk exactly once."""
        if outcome and count:
            root = self._record(scope, endpoint, outcome > 0, count, start=start,
                                following=following, vote=outcome)
            return root if outcome > 0 else None

    def update(self, scope, ident, reward, limit=None):
        # Every positive outcome can seed a subgoal. Ratings inside it are costs
        # or payoffs, never boundaries. Parent links encode the actual episode.
        root = None
        if reward > 0:
            root = self._record(scope, ident, True, limit or self.budget)
        # Terminal skill votes depend only on completion. A late cost can
        # change a provisional subgoal, never the terminal vote.
        endpoints = self.db.execute("""SELECT v.endpoint FROM live_skill_votes v
            JOIN live_decisions d ON d.id=v.endpoint WHERE v.start=? AND d.terminal IS NOT 1""",
                                    (ident,)).fetchall()
        for (endpoint,) in endpoints:
            rows = self.db.execute("""SELECT v.start,v.skill,v.vote,d.reward
                FROM live_skill_votes v JOIN live_decisions d ON d.id=v.start
                WHERE v.endpoint=? ORDER BY v.start DESC""", (endpoint,)).fetchall()
            value = 0.
            for start, skill, old, local in rows:
                value = (local or 0.) + self.discount * value
                vote = (value > 0) - (value < 0)
                if vote != old:
                    self.db.execute("""UPDATE live_skills SET successes=successes+?,failures=failures+?
                        WHERE id=?""", ((vote > 0) - (old > 0), (vote < 0) - (old < 0), skill))
                    self.db.execute('UPDATE live_skill_votes SET vote=? WHERE endpoint=? AND start=?',
                                    (vote, endpoint, start))
        return root
