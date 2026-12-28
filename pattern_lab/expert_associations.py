"""Cross-modal associations learned from real co-presence and action effects."""
from collections import defaultdict
import math


class Associations:
    def __init__(self, db):
        self.db = db
        db.executescript("""
            CREATE TABLE IF NOT EXISTS specialist_exposure (
                feature TEXT PRIMARY KEY, n INTEGER);
            CREATE TABLE IF NOT EXISTS specialist_links (
                source TEXT, target TEXT, n INTEGER,
                PRIMARY KEY(source,target));
            CREATE INDEX IF NOT EXISTS specialist_neighbors ON specialist_links(source,n DESC);
        """)

    def recall(self, cues, limit):
        # Rank potential associates by lift over the independent background.
        # Several correlated cues may suggest the same identity only once.
        total = self.db.execute("SELECT n FROM specialist_exposure WHERE feature=''").fetchone()
        if not total:
            return []
        proposed = {}
        for source in cues:
            rows = self.db.execute("""SELECT l.target,l.n,s.n,t.n FROM specialist_links l
                JOIN specialist_exposure s ON s.feature=l.source
                JOIN specialist_exposure t ON t.feature=l.target
                WHERE l.source=? ORDER BY l.n DESC LIMIT ?""", (source,limit))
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
        self.db.executemany("""INSERT INTO specialist_exposure VALUES (?,1)
            ON CONFLICT(feature) DO UPDATE SET n=n+1""", ((k,) for k in ['',*cues]))
        self.db.executemany("""INSERT INTO specialist_links VALUES (?,?,1)
            ON CONFLICT(source,target) DO UPDATE SET n=n+1""",
            ((a,b) for a,first in cues.items() for b,second in cues.items() if first!=second))
        return ['associate/' + k for k in recalled]
