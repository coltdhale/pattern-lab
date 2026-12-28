"""Cross-modal associations learned from real co-presence and action effects."""
from collections import defaultdict
import math


class Associations:
    def __init__(self, db):
        self.db = db
        # String keys were copied into both sides of every pair and both
        # indexes. Give a feature a permanent integer ID, including over VACUUM.
        columns = [r[1] for r in db.execute('PRAGMA table_info(specialist_exposure)')]
        legacy = columns == ['feature', 'n']
        with db:
            if legacy:
                db.execute('SAVEPOINT intern_features')
                # Release this redundant index first to make room on full saves.
                db.execute('DROP INDEX IF EXISTS specialist_neighbors')
                db.execute('ALTER TABLE specialist_exposure RENAME TO old_exposure')
                db.execute('ALTER TABLE specialist_links RENAME TO old_links')
            db.execute("""CREATE TABLE IF NOT EXISTS specialist_exposure (
                id INTEGER PRIMARY KEY, feature TEXT UNIQUE NOT NULL, n INTEGER NOT NULL)""")
            db.execute("""CREATE TABLE IF NOT EXISTS specialist_links (
                source INTEGER, target INTEGER, n INTEGER NOT NULL,
                PRIMARY KEY(source,target)) WITHOUT ROWID""")
            if legacy:
                db.execute('INSERT INTO specialist_exposure SELECT rowid,feature,n FROM old_exposure')
                db.execute("""INSERT INTO specialist_links
                    SELECT a.id,b.id,l.n FROM old_links l
                    JOIN specialist_exposure a ON a.feature=l.source
                    JOIN specialist_exposure b ON b.feature=l.target""")
                if db.execute('SELECT count(*) FROM old_links').fetchone() != db.execute(
                        'SELECT count(*) FROM specialist_links').fetchone():
                    raise ValueError('Unresolved specialist association during migration')
                db.execute('DROP TABLE old_links')
                db.execute('DROP TABLE old_exposure')
            db.execute("""CREATE INDEX IF NOT EXISTS specialist_neighbors
                       ON specialist_links(source,n DESC)""")
        if legacy:
            db.execute('VACUUM')

    def recall(self, cues, limit):
        # Rank potential associates by lift over the independent background.
        # Several correlated cues may suggest the same identity only once.
        total = self.db.execute("SELECT n FROM specialist_exposure WHERE feature=''").fetchone()
        if not total:
            return []
        proposed = {}
        for source in cues:
            rows = self.db.execute("""SELECT t.feature,l.n,s.n,t.n FROM specialist_exposure s
                JOIN specialist_links l ON s.id=l.source
                JOIN specialist_exposure t ON t.id=l.target
                WHERE s.feature=? ORDER BY l.n DESC,l.target LIMIT ?""", (source,limit))
            for target, together, left, right in rows:
                if target in cues or together < 2:
                    continue
                excess = together - left * right / total[0]
                if excess > 0:
                    value = excess / math.sqrt((1+left)*(1+right))
                    proposed[target] = max(proposed.get(target, 0.), value)
        return sorted(proposed, key=lambda f:(-proposed[f], f))[:limit]

    def experience(self, working, previous, prior, limit):
        # Preserve literal co-occurrences separately from inferred associations.
        # The latter are never fed back into these counts.
        groups = defaultdict(list)
        for firing in working['selected']:
            if len(firing.name) <= 220:
                groups[firing.channel].append(firing.name)
        if previous and len(previous['action']) <= 200:
            groups['previous-action'].append('act/' + previous['action'])
        if prior:
            prior_cues, _, _ = prior
            groups['previous-observation'].extend('past/' + k for k in prior_cues[:limit]
                                                   if len(k) <= 210 and not k.startswith(
                                                       ('past/', 'associate/', 'expert/', 'observer/', 'prior/')))
        cues = {}
        for channel, entries in groups.items():
            for feature in entries[:limit]:
                cues.setdefault(feature,channel)
        recalled = self.recall(cues,limit)
        self.db.executemany("""INSERT INTO specialist_exposure(feature,n) VALUES (?,1)
            ON CONFLICT(feature) DO UPDATE SET n=n+1""", ((k,) for k in ['',*cues]))
        ids = dict(self.db.execute('SELECT feature,id FROM specialist_exposure WHERE feature IN (' +
                                   ','.join('?' for _ in cues) + ')', tuple(cues)))
        self.db.executemany("""INSERT INTO specialist_links VALUES (?,?,1)
            ON CONFLICT(source,target) DO UPDATE SET n=n+1""",
            ((ids[a],ids[b]) for a,first in cues.items() for b,second in cues.items() if first!=second))
        return ['associate/' + k for k in recalled]
