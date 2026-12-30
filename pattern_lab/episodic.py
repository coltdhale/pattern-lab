"""Evidence-indexed observations shared across streams and task scopes."""
import json
import math


class EpisodicMemory:
    def __init__(self, db):
        self.db = db
        db.executescript('''
            CREATE TABLE IF NOT EXISTS episode_observations (
                id INTEGER PRIMARY KEY, stream TEXT, stamp REAL, symbols TEXT, sensors TEXT);
            CREATE TABLE IF NOT EXISTS episode_boundaries (stream TEXT PRIMARY KEY, id INTEGER);
            CREATE TABLE IF NOT EXISTS episode_menus (id INTEGER PRIMARY KEY, actions TEXT);
            CREATE TABLE IF NOT EXISTS episode_terms (
                episode INTEGER, role TEXT, value TEXT,
                PRIMARY KEY(episode, role, value));
            CREATE INDEX IF NOT EXISTS episodes_by_value ON episode_terms(value, episode DESC);
            CREATE INDEX IF NOT EXISTS episodes_by_role_value ON episode_terms(value, role, episode DESC);
            CREATE INDEX IF NOT EXISTS episode_locations ON episode_observations(
                stream,json_extract(sensors,'$[0]'),json_extract(sensors,'$[1]'));
            CREATE TABLE IF NOT EXISTS episode_transitions (
                source INTEGER, action TEXT, target INTEGER,
                PRIMARY KEY(source, action, target));
            CREATE INDEX IF NOT EXISTS episodes_by_action ON episode_transitions(action);
        ''')

    @staticmethod
    def terms(symbols):
        for token in symbols or ():
            role, separator, value = token.partition('/')
            if separator and value:
                yield role, value

    def record(self, ident, item, stamp):
        symbols = item.get('symbols') or []
        with self.db:
            inserted = self.db.execute('INSERT OR IGNORE INTO episode_observations VALUES (?,?,?,?,?)',
                                       (ident, item.get('stream'), stamp, json.dumps(symbols),
                                        json.dumps(item.get('sensors'))))
            if item.get('reset_context'):
                self.db.execute('''INSERT INTO episode_boundaries VALUES (?,?)
                    ON CONFLICT(stream) DO UPDATE SET id=max(id, excluded.id)''', (item['stream'], ident))
            if item.get('actions'):
                self.db.execute('INSERT OR IGNORE INTO episode_menus VALUES (?,?)',
                                (ident, json.dumps(item['actions'])))
            if not inserted.rowcount:
                return
            self.db.executemany('INSERT OR IGNORE INTO episode_terms VALUES (?,?,?)',
                                ((ident, role, value) for role, value in self.terms(symbols)))

    def recall(self, symbols, limit=8):
        roles = {}
        for role, value in self.terms(symbols):
            roles.setdefault(value, set()).add(role)
        values = sorted(roles)
        if not values:
            return []
        scores = {}
        for value in values[:32]:
            count = self.db.execute('SELECT count(*) FROM episode_terms WHERE value=?', (value,)).fetchone()[0]
            weight = 1.0 / math.sqrt(1 + count)
            # Preserve a sample from each role. A frequent current role can
            # otherwise crowd out the same value observed in another role.
            candidates = {}
            seen_roles = [row[0] for row in self.db.execute(
                'SELECT DISTINCT role FROM episode_terms WHERE value=? ORDER BY role LIMIT 32', (value,))]
            for role in seen_roles:
                for episode, in self.db.execute(
                        'SELECT episode FROM episode_terms WHERE value=? AND role=? ORDER BY episode DESC LIMIT ?',
                        (value, role, limit * 4)):
                    cross_role = role not in roles[value]
                    candidates[episode] = max(candidates.get(episode, 0.0), weight * (2 if cross_role else 1))
            for episode, contribution in candidates.items():
                scores[episode] = scores.get(episode, 0.0) + contribution
        ranked = sorted(scores, key=lambda episode: (scores[episode], episode), reverse=True)[:limit]
        results = []
        for ident in ranked:
            row = self.db.execute('SELECT stream,stamp,symbols,sensors FROM episode_observations WHERE id=?', (ident,)).fetchone()
            if row:
                links = self.db.execute('''SELECT t.action,o.id,o.symbols,o.sensors
                    FROM episode_transitions t JOIN episode_observations o ON o.id=t.target
                    WHERE t.source=? ORDER BY t.target DESC LIMIT 4''', (ident,)).fetchall()
                results.append(dict(id=ident, stream=row[0], stamp=row[1], symbols=json.loads(row[2]),
                                    sensors=json.loads(row[3]), score=scores[ident],
                                    transitions=[dict(action=a, target=i, symbols=json.loads(s),
                                                      sensors=json.loads(v)) for a,i,s,v in links]))
        return results

    def link(self, source, action, target):
        if source == target:
            return
        with self.db:
            existing = self.db.execute(
                'SELECT count(*) FROM episode_observations WHERE id IN (?,?)', (source, target)).fetchone()[0]
            if existing != 2:
                raise ValueError('Transition requires two recorded observations')
            self.db.execute('INSERT OR IGNORE INTO episode_transitions VALUES (?,?,?)',
                            (source, action, target))

    def predict(self, observation, budget=32):
        """Project observed transitions using the current sensory location."""
        sensors = observation.get('sensors')
        if not sensors:
            return []
        # Compare only shared spatial channels. Other readings vary over time.
        actions = observation.get('actions') or []
        if len(sensors)<2 or not actions:
            return []
        # A continuously changing reading must not fragment support for
        # the same destination or crowd legal controls out of the shortlist.
        marks = ','.join('?' for _ in actions)
        query = f"""SELECT t.action, json_extract(b.sensors,'$[0]') AS x,
                          json_extract(b.sensors,'$[1]') AS y, count(*) AS support
                   FROM episode_transitions t
                   JOIN episode_observations a ON t.source=a.id
                   JOIN episode_observations b ON t.target=b.id
                   WHERE a.stream=? AND json_extract(a.sensors,'$[0]')=?
                   AND json_extract(a.sensors,'$[1]')=?
                   AND t.action IN ({marks}) AND json_array_length(b.sensors)>=2
                   GROUP BY t.action, x, y ORDER BY support DESC,t.action,x,y LIMIT ?"""
        return [(action, str([x,y]), support)
                for action,x,y,support in self.db.execute(query,
                    (observation.get('stream'),*sensors[:2],*actions,budget))]

    def routes(self, item, limit=64):
        """Join observed movements to previous cross-role sightings, one step at a time."""
        from collections import deque
        sensors = item.get('sensors') or []
        if not item.get('goal') or len(sensors) < 2:
            return []
        origin = tuple(sensors[:2])
        targets = {}
        for role, value in self.terms(item.get('symbols')):
            rows = self.db.execute("""
                SELECT e.id,e.sensors FROM episode_terms t JOIN episode_observations e
                ON e.id=t.episode WHERE t.value=? AND t.role<>? AND e.stream=?
                ORDER BY t.episode DESC LIMIT 1""", (value, role, item['stream']))
            for ident, raw in rows:
                position = json.loads(raw) or []
                if len(position) >= 2 and tuple(position[:2]) != origin:
                    targets.setdefault(tuple(position[:2]), ident)
        if not targets:
            return []
        queue = deque([(origin, [])])
        visited = {origin}
        results = []
        while queue and len(visited) <= limit:
            point, path = queue.popleft()
            if point in targets:
                results.append(dict(evidence=targets[point], actions=path, destination=point))
                if len(results) == 4:
                    break
            if len(path) >= 16:
                continue
            moves = self.db.execute("""SELECT t.action,json_extract(b.sensors,'$[0]'),
                    json_extract(b.sensors,'$[1]'),count(*) AS n
                FROM episode_observations a JOIN episode_transitions t ON t.source=a.id
                JOIN episode_observations b ON b.id=t.target
                WHERE a.stream=? AND json_extract(a.sensors,'$[0]')=?
                AND json_extract(a.sensors,'$[1]')=?
                GROUP BY 1,2,3 ORDER BY n DESC,1,2,3 LIMIT 32""", (item['stream'], *point))
            for action, x, y, _ in moves:
                if not path and action not in item.get('actions', []):
                    continue
                if x is None or y is None or (x,y) in visited:
                    continue
                visited.add((x,y))
                queue.append(((x,y), path+[action]))
        return results

    def commitment(self, item, routes):
        """Keep a selected episode across observations and recheck its route."""
        stream = item['stream']
        self.db.execute('CREATE TABLE IF NOT EXISTS episode_focus (stream TEXT PRIMARY KEY, goal TEXT, evidence INTEGER)')
        previous = self.db.execute('SELECT goal,evidence FROM episode_focus WHERE stream=?', (stream,)).fetchone()
        goal = item.get('goal')
        # Only present bindings can sustain a hypothesis across observations.
        # A goal label alone can be shared by many different commitments.
        bindings = set(self.terms(item.get('symbols')))
        with self.db:
            if not goal or item.get('reset_context'):
                self.db.execute('DELETE FROM episode_focus WHERE stream=?', (stream,))
                previous = None
            if not goal:
                return None
            continued = False
            if previous and previous[0] == goal:
                for i, proposal in enumerate(routes):
                    if proposal['evidence'] != previous[1]:
                        continue
                    prior = self.db.execute('SELECT symbols FROM episode_observations WHERE id=?',
                                            (previous[1],)).fetchone()
                    if prior and any(v == old_value and role != old_role
                                     for old_role, old_value in self.terms(json.loads(prior[0]))
                                     for role, v in bindings):
                        routes.insert(0, routes.pop(i))
                        continued = True
                        break
            plan = routes[0] if routes else None
            if plan:
                self.db.execute('INSERT OR REPLACE INTO episode_focus VALUES (?,?,?)',
                                (stream, goal, plan['evidence']))
            return dict(first=plan['actions'][0] if plan else None,
                        evidence=plan['evidence'] if plan else None,
                        destination=plan.get('destination') if plan else None,
                        length=len(plan['actions']) if plan else 0, continued=continued)
