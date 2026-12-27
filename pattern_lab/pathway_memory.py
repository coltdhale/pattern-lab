"""Persistent replay, adaptive scalar primitives and contextual strategy evidence."""
import json
import math


class PathwayMemory:
    def __init__(self, db):
        self.db = db
        db.executescript("""
            CREATE TABLE IF NOT EXISTS pathway_experiences (
                context TEXT PRIMARY KEY, surprise REAL NOT NULL, encounters INTEGER NOT NULL);
            CREATE INDEX IF NOT EXISTS pathway_priority ON pathway_experiences(surprise DESC);
            CREATE TABLE IF NOT EXISTS pathway_strategies (
                context TEXT, source TEXT, hits REAL, misses REAL, PRIMARY KEY(context,source));
            CREATE TABLE IF NOT EXISTS pathway_recall (
                signature TEXT, source TEXT, hits REAL, misses REAL,
                PRIMARY KEY(signature,source));
            CREATE TABLE IF NOT EXISTS pathway_recall_checks (
                context TEXT, source TEXT, gain REAL, trials INTEGER,
                PRIMARY KEY(context,source));
            CREATE TABLE IF NOT EXISTS pathway_shapes (
                id INTEGER PRIMARY KEY, leaves TEXT);
            CREATE INDEX IF NOT EXISTS pathway_by_shape ON pathway_shapes(leaves);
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
            CREATE TABLE IF NOT EXISTS pathway_rechecks (
                id INTEGER PRIMARY KEY, remaining INTEGER);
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

    def score_routes(self, records, targets):
        """Update a prediction only once the observation it refers to is available."""
        outcomes = []
        for record in records:
            source = record['source']
            context = record['context']
            correct = int(record['guess'] in targets)
            outcomes.append((source, correct))
            self.db.execute("""INSERT INTO pathway_strategies VALUES (?,?,?,?)
                ON CONFLICT(context,source) DO UPDATE SET
                hits=.95*hits+excluded.hits, misses=.95*misses+excluded.misses""",
                            (context, source, correct, 1-correct))
            if record['signature']:
                self.db.execute("""INSERT INTO pathway_recall VALUES (?,?,?,?)
                    ON CONFLICT(signature,source) DO UPDATE SET
                    hits=.95*hits+excluded.hits, misses=.95*misses+excluded.misses""",
                                (record['signature'], source, correct, 1-correct))
            if record['conditional'] is not None:
                # Compare the two estimates issued before this target was available.
                gain = (record['ordinary']-correct)**2 - (record['conditional']-correct)**2
                self.db.execute("""INSERT INTO pathway_recall_checks VALUES (?,?,?,1)
                    ON CONFLICT(context,source) DO UPDATE SET
                    gain=.95*gain+excluded.gain,trials=trials+1""", (context,source,gain))
        return outcomes

    def route(self, state, candidates, previous, target):
        outcomes = self.score_routes(previous, {target}) if target else []
        signature = json.dumps(sorted(outcomes), separators=(',', ':')) if outcomes else None
        predictions = {}
        evidence = {}
        for item in sorted(candidates, key=lambda item: item['score'], reverse=True):
            source = item['source']
            if source not in predictions:
                row = self.db.execute("""SELECT hits,misses FROM pathway_strategies
                    WHERE context=? AND source=?""", (state, source)).fetchone() or (0., 0.)
                hits, misses = row
                ordinary = (2 + hits) / (2 + hits + misses)
                conditional = None
                recalled = self.db.execute("""SELECT hits,misses FROM pathway_recall
                    WHERE signature=? AND source=?""", (signature, source)).fetchone()
                if recalled:
                    good, bad = recalled
                    # The context-only estimate supplies a prior for sparse matching histories.
                    conditional = (2*ordinary + good) / (2 + good + bad)
                checks = self.db.execute("""SELECT gain,trials FROM pathway_recall_checks
                    WHERE context=? AND source=?""", (state, source)).fetchone() or (0., 0)
                use_recall = conditional is not None and checks[0] > 0
                predictions[source] = dict(source=source, context=state, signature=signature,
                                           guess=item['text'], ordinary=ordinary, conditional=conditional)
                evidence[source] = dict(weight=conditional if use_recall else ordinary,
                                        used_recall=use_recall, ordinary=ordinary, conditional=conditional,
                                        prior_loss_improvement=checks[0], comparisons=checks[1])
            item['score'] *= evidence[source]['weight']
        return list(predictions.values()), dict(previous_outcomes=outcomes, sources=evidence)

    def shape(self, pair):
        # Conjunction is commutative and idempotent. A temporal or positional
        # relation remains a single leaf, preserving its internal order.
        leaves = set()
        for name in pair:
            if name.startswith('pair/'):
                ident = int(name.split('/')[1])
                row = self.db.execute('SELECT leaves FROM pathway_shapes WHERE id=?', (ident,)).fetchone()
                if row:
                    leaves.update(json.loads(row[0]))
                    continue
            leaves.add(name)
        return json.dumps(sorted(leaves))

    def review(self, ident):
        """Protect dependencies and evidence of benefit on any real task."""
        row = self.db.execute("""SELECT u.dependents,u.archived,q.gain,q.trials,r.gain,r.weight,
                o.gain,o.weight FROM pathway_usage u
            LEFT JOIN pathway_quality q ON q.node='pair/'||u.id
            LEFT JOIN pathway_returns r ON r.id=u.id
            LEFT JOIN pathway_outcomes o ON o.id=u.id WHERE u.id=?""", (ident,)).fetchone()
        if not row:
            return
        dependents, archived, *stats = row
        scores = [(gain, weight) for gain, weight in zip(stats[::2], stats[1::2]) if weight]
        if dependents or any(gain > 0 for gain, _ in scores):
            if archived:
                self.db.execute('UPDATE pathway_usage SET archived=0 WHERE id=?', (ident,))
                self.db.execute('DELETE FROM pathway_rechecks WHERE id=?', (ident,))
            return
        if not archived and any(n > 1 and gain < -math.sqrt(n) for gain, n in scores):
            self.db.execute('UPDATE pathway_usage SET archived=1 WHERE id=?', (ident,))
            wait = math.ceil(math.sqrt(sum(n for _, n in scores)))
            self.db.execute('INSERT OR REPLACE INTO pathway_rechecks VALUES (?,?)', (ident, wait))

    def propose(self, pair):
        shape = self.shape(pair)
        prior = self.db.execute('SELECT id FROM pathway_shapes WHERE leaves=? ORDER BY id LIMIT 1',
                                (shape,)).fetchone()
        if prior:
            # Repeated replay may eventually reopen a retired leaf for
            # new evidence. A single duplicate proposal cannot erase a loss.
            if self.db.execute("""UPDATE pathway_rechecks SET remaining=remaining-1
                    WHERE id=? AND remaining>0""", prior).rowcount:
                return False
            self.db.execute('DELETE FROM pathway_rechecks WHERE id=?', prior)
            self.db.execute('UPDATE pathway_usage SET archived=0 WHERE id=?', prior)
            return False
        cursor = self.db.execute('INSERT INTO pathway_pairs(a,b) VALUES (?,?)', pair)
        ident = cursor.lastrowid
        self.register(ident, pair)
        self.db.execute('INSERT INTO pathway_shapes VALUES (?,?)', (ident, shape))
        return True

    def register(self, ident, pair):
        parents = [int(n.split('/')[1]) for n in pair if n.startswith('pair/')]
        depth = 1
        for parent in parents:
            row = self.db.execute('SELECT depth FROM pathway_usage WHERE id=?', (parent,)).fetchone()
            if row:
                depth = max(depth, 1 + row[0])
                self.db.execute('UPDATE pathway_usage SET dependents=dependents+1,archived=0 WHERE id=?', (parent,))
        self.db.execute('INSERT INTO pathway_usage(id,depth) VALUES (?,?)', (ident, depth))
