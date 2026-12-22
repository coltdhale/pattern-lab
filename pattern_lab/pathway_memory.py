"""Persistent replay, adaptive scalar primitives and contextual strategy evidence."""
import json


class PathwayMemory:
    def __init__(self, db):
        self.db = db
        db.executescript("""
            CREATE TABLE IF NOT EXISTS pathway_experiences (
                context TEXT PRIMARY KEY, surprise REAL NOT NULL, encounters INTEGER NOT NULL);
            CREATE INDEX IF NOT EXISTS pathway_priority ON pathway_experiences(surprise DESC);
            CREATE TABLE IF NOT EXISTS pathway_strategies (
                context TEXT, source TEXT, hits REAL, misses REAL, PRIMARY KEY(context,source));
            CREATE TABLE IF NOT EXISTS pathway_effects (
                action TEXT, effect TEXT, hits INTEGER, PRIMARY KEY(action,effect));
            CREATE INDEX IF NOT EXISTS pathway_effect_best ON pathway_effects(action,hits DESC,effect);
            CREATE TABLE IF NOT EXISTS pathway_units (
                channel INTEGER PRIMARY KEY, bias REAL, weight REAL);
            CREATE TABLE IF NOT EXISTS pathway_usage (
                id INTEGER PRIMARY KEY REFERENCES pathway_pairs(id), depth INTEGER,
                dependents INTEGER DEFAULT 0, archived INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS pathway_domains (
                id INTEGER, domain TEXT, PRIMARY KEY(id,domain));
            CREATE INDEX IF NOT EXISTS pathway_child ON pathway_pairs(b);
        """)

    def remember(self, nodes, surprise):
        self.db.execute("""INSERT INTO pathway_experiences VALUES (?,?,1)
            ON CONFLICT(context) DO UPDATE SET encounters=encounters+1,
            surprise=max(surprise,excluded.surprise)""", (json.dumps(nodes), surprise))

    def pop(self):
        row = self.db.execute("""SELECT context FROM pathway_experiences
            ORDER BY surprise DESC,rowid LIMIT 1""").fetchone()
        if row:
            self.db.execute('DELETE FROM pathway_experiences WHERE context=?', row)
            return json.loads(row[0])
        return []

    def observe_effects(self, action, effects):
        self.db.executemany("""INSERT INTO pathway_effects VALUES (?,?,1)
            ON CONFLICT(action,effect) DO UPDATE SET hits=hits+1""",
                            ((action, effect) for effect in effects))

    def simulate(self, action):
        row = self.db.execute("""SELECT effect FROM pathway_effects WHERE action=?
            ORDER BY hits DESC,effect LIMIT 1""", (action,)).fetchone()
        return row[0] if row else None

    def sensor_features(self, current, previous):
        signals = []
        for channel, (value, old) in enumerate(zip(current, previous)):
            row = self.db.execute('SELECT bias,weight FROM pathway_units WHERE channel=?',
                                  (channel,)).fetchone()
            bias, weight = row or (0., 1.)
            residual = value - (bias + weight * old)
            # Normalized least mean squares on each successive real sensor pair.
            rate = .25 / (1 + old * old)
            self.db.execute('INSERT OR REPLACE INTO pathway_units VALUES (?,?,?)',
                            (channel, bias + rate*residual, weight + rate*residual*old))
            signals.append(f'innovation/{channel}/{(residual > 0) - (residual < 0)}')
        return signals

    def route(self, state, candidates, previous, target):
        if previous and target:
            for context, source, guess in previous:
                correct = guess == target
                self.db.execute("""INSERT INTO pathway_strategies VALUES (?,?,?,?)
                    ON CONFLICT(context,source) DO UPDATE SET
                    hits=.95*hits+excluded.hits, misses=.95*misses+excluded.misses""",
                                (context, source, int(correct), int(not correct)))
        predictions = []
        sources = set()
        for item in sorted(candidates, key=lambda item: item['score'], reverse=True):
            source = item['source']
            if source not in sources:
                predictions.append((state, source, item['text']))
                sources.add(source)
            row = self.db.execute('SELECT hits,misses FROM pathway_strategies WHERE context=? AND source=?',
                                  (state, source)).fetchone()
            if row:
                hits, misses = row
                # Shrink confidence when the strategy accumulates misses.
                item['score'] *= (2 + hits) / (2 + hits + misses)
        return predictions

    def register(self, ident, pair):
        parents = [int(n.split('/')[1]) for n in pair if n.startswith('pair/')]
        depth = 1
        for parent in parents:
            row = self.db.execute('SELECT depth FROM pathway_usage WHERE id=?', (parent,)).fetchone()
            if row:
                depth = max(depth, 1 + row[0])
                self.db.execute('UPDATE pathway_usage SET dependents=dependents+1,archived=0 WHERE id=?', (parent,))
        self.db.execute('INSERT INTO pathway_usage(id,depth) VALUES (?,?)', (ident, depth))
