"""Optional recall of unfinished predictions. No task labels or reward inputs."""
from collections import Counter, defaultdict, deque
import json
import math

from .advisory import evolve
from .live_features import identity
from .live_intentions import anchor

WINDOWS = (1, 4, 16, 64)


def distribution(rows, weights):
    counts = Counter()
    for row, weight in zip(rows, weights):
        counts[row['effect']] += weight
    total = sum(counts.values())
    return {k: v/total for k, v in counts.items() if v > 0}


def loss(prediction, observed):
    # Half the multiclass Brier loss. A previously unseen result is a miss.
    return .5 * (1 + sum(v*v for v in prediction.values()) - 2*prediction.get(observed, 0.))


def forecast(rows, scene, history, trust, only=None):
    """Each longer model can see only earlier encounters inside its window."""
    if not rows:
        return {}
    weights = [1/(1+i/16) for i in range(len(rows))]
    predictions = {'action': distribution(rows, weights)}
    current = set(scene)
    weights = [weight * (1+len(current.intersection(row['scene'])))**2
               for row, weight in zip(rows, weights)]
    predictions['visible'] = distribution(rows, weights)
    for lower, width in zip((0, *WINDOWS), WINDOWS):
        context = {key for age, key in history if age <= width}
        if only is not None and only != width:
            continue
        if not context or (only is None and not any(lower < age <= width for age, _ in history)):
            continue
        adjusted = []
        for row, weight in zip(rows, weights):
            other = {key for age, key in row['history'] if age <= width}
            overlap = sum(trust.get(key, 1.) for key in sorted(context & other)) / sum(
                trust.get(key, 1.) for key in sorted(context | other))
            adjusted.append(weight * (1+3*overlap))
        predictions[str(width)] = distribution(rows, adjusted)
    return predictions


def evaluate(graph, start, path):
    """Probability of attempting the proposed experiment on a fixed route."""
    states, result = {start: 1.}, 0.
    for control in path:
        following = Counter()
        for state, probability in states.items():
            move = graph.get(state, {}).get(control)
            if not move:
                continue
            if move['terminal']:
                result += probability
            else:
                for destination, weight in move['outcomes'].items():
                    following[destination] += probability * weight
        states = dict(following.most_common(8))
    return min(1., result)


def alternatives(route):
    # A removed or swapped step never gets repaired by silently adding a
    # different control. Unknown transitions carry no probability forward.
    yield route
    for i in range(len(route)-1):
        yield route[:i] + route[i+1:]
        if i+2 < len(route):
            yield route[:i] + (route[i+1], route[i]) + route[i+2:]


class SelfStudy:
    def __init__(self, db):
        self.db = db
        db.executescript("""
            CREATE TABLE IF NOT EXISTS study_log (
                decision INTEGER PRIMARY KEY, site TEXT, action TEXT, stamp REAL,
                assigned INTEGER, boundary INTEGER, error REAL, token TEXT, body TEXT);
            CREATE INDEX IF NOT EXISTS study_by_action ON study_log(action, decision DESC);
            CREATE TABLE IF NOT EXISTS study_methods (
                action TEXT, method TEXT, trials INTEGER, gain REAL, recent REAL, paired REAL,
                PRIMARY KEY(action,method)) WITHOUT ROWID;
            CREATE TABLE IF NOT EXISTS study_credit (
                action TEXT, cue TEXT, mass REAL, gain REAL, decision INTEGER,
                PRIMARY KEY(action,cue)) WITHOUT ROWID;
            CREATE INDEX IF NOT EXISTS study_retire ON study_credit(decision);
            CREATE TABLE IF NOT EXISTS study_break (id INTEGER PRIMARY KEY);
            CREATE TABLE IF NOT EXISTS study_focus (id INTEGER PRIMARY KEY, body TEXT);
        """)
        saved = db.execute('SELECT body FROM study_focus WHERE id=1').fetchone()
        self.focus = json.loads(saved[0]) if saved else None
        self.pending = None
        self.report = None
        self.boundary = bool(db.execute('SELECT 1 FROM study_break').fetchone())

    def reset(self):
        self.focus = self.pending = self.report = None
        self.boundary = True
        self.db.execute('DELETE FROM study_focus')
        self.db.execute('INSERT OR IGNORE INTO study_break VALUES(1)')

    def prepare(self, item, inferred, budget):
        self.site = anchor(item)
        self.stamp = item['timing']['active']
        self.scene = [identity(s)[:16] for s in sorted(set(item.get('symbols') or ()) - set(inferred))[:24]]
        self.scene.append(self.site)
        self.history = []
        self.routes = {}
        self.variants = 0
        self.status = 'idle'
        self.assigned = bool(item.get('goal'))
        paused = self.assigned or self.boundary
        rows = self.db.execute('SELECT decision,site,action,stamp,assigned,boundary,error,token FROM study_log ORDER BY decision DESC LIMIT 1024')
        edges = defaultdict(Counter)
        errors = defaultdict(list)
        later = self.site
        recent = not self.boundary
        for age, (decision, site, action, stamp, assigned, boundary, error, token) in enumerate(rows, 1):
            if recent and age <= 64 and site == self.site:
                delay = int(max(0., self.stamp-stamp)).bit_length()
                self.history.append((age, identity([action, token, delay])[:20]))
            if not paused and not assigned:
                edges[site, action][later] += 1
            if not assigned and error is not None:
                errors[site, action].append((error, decision))
            later = site
            paused = boundary or assigned
            recent = recent and not boundary
        if self.assigned:
            if self.focus:
                self.status = 'suspended'
            return {}
        # Use the planner's usual unresolved-error criterion. Only revisit
        # questions with evidence of learning progress on later observations.
        priorities = {}
        for key, observations in errors.items():
            n = len(observations)
            if n < 3:
                continue
            fast = sum(e for e, _ in observations[:2])/2
            slow = sum(e for e, _ in observations)/n
            if 0 < fast < slow:
                priorities[key] = fast/math.sqrt(1+n)
        graph = defaultdict(dict)
        for (site, action), counts in edges.items():
            if site == self.site and action not in item['actions']:
                continue
            total = 1 + sum(counts.values())
            graph[site][action] = dict(terminal=0., outcomes={k: v/total for k,v in counts.most_common(4)})
        # Find supported prefixes. A goal identifies a past question, never
        # a privileged destination. Rebuild the route after each observation.
        paths = {self.site: ()}
        queue = deque([self.site])
        while queue and len(paths) < 2*budget:
            site = queue.popleft()
            if len(paths[site]) >= min(15, budget):
                continue
            for action, move in graph[site].items():
                for dest in move['outcomes']:
                    if dest not in paths:
                        paths[dest] = paths[site] + (action,)
                        queue.append(dest)
        candidates = {key: p * .9**len(paths[key[0]]) for key,p in priorities.items()
                      if key[0] in paths and key[1] in graph[key[0]]}
        if self.focus:
            previous = tuple(self.focus['key'])
            if self.focus['left'] <= 0 or previous not in candidates:
                self.status = 'expired' if self.focus['left'] <= 0 else 'reconsidered'
                candidates.pop(previous, None)
                self.focus = None
        if not self.focus and candidates:
            target = max(candidates, key=candidates.get)
            self.focus = dict(key=list(target), left=2*len(paths[target[0]])+4,
                              origin=errors[target][0][1])
            self.status = 'proposed'
        if not self.focus:
            return {}
        target = tuple(self.focus['key'])
        site, action = target
        graph[site][action] = dict(terminal=1., outcomes={})
        direct = paths[site] + (action,)
        seeds = [direct]
        for _, path in evolve(graph, self.site, budget, item['tick']).values():
            if action in path:
                seeds.append(path)
        inspected = set()
        for seed in seeds:
            for path in alternatives(seed):
                if path in inspected:
                    continue
                inspected.add(path)
                self.variants += 1
                probability = evaluate(graph, self.site, path)
                score = probability * priorities[target] * .9**(len(path)-1)
                if score > self.routes.get(path[0], (0.,))[0]:
                    self.routes[path[0]] = (score, path)
        self.focus['left'] -= 1
        return {a: (score, site, action) for a, (score, _) in self.routes.items()}

    def commit(self, item, action):
        if self.focus and not self.assigned:
            if self.focus['key'] == [self.site, action]:
                self.status = 'attempted'
            elif action not in self.routes:
                self.status = 'deferred'
            elif self.status != 'proposed':
                self.status = 'continued'
        rows = [json.loads(data) for data, in self.db.execute(
            'SELECT body FROM study_log WHERE action=? ORDER BY decision DESC LIMIT 128', (action,))]
        keys = sorted({key for _, key in self.history})
        trust = {}
        if keys:
            marks = ','.join('?' for _ in keys)
            for key, mass, total in self.db.execute(
                    f'SELECT cue,mass,gain FROM study_credit WHERE action=? AND cue IN ({marks})',
                    (action, *keys)):
                trust[key] = max(.1, 1 + total/(1+mass))
        predictions = forecast(rows, self.scene, self.history, trust)
        # Hold the chosen control and other cues fixed. Sample across the
        # span, including the oldest distinct encounter in the window.
        self.omitted = {}
        widths = [int(name) for name in predictions if name.isdigit()]
        if widths:
            width = max(widths)
            cues = list(dict.fromkeys(key for age,key in self.history if age <= width))
            for i in sorted({round(j*(len(cues)-1)/3) for j in range(4)}):
                cue = cues[i]
                reduced = [(age,key) for age,key in self.history if key != cue]
                partial = forecast(rows, self.scene, reduced, trust, only=width)
                self.omitted[cue] = (predictions[str(width)], partial.get(str(width), partial['visible']))
        ratings = {name: (count, gain, recent, paired) for name,count,gain,recent,paired in self.db.execute(
            'SELECT method,trials,gain,recent,paired FROM study_methods WHERE action=?', (action,))}
        method, best = 'action', 0.
        for name in predictions:
            n, gain, recent, paired = ratings.get(name, (0,0.,0.,0.))
            merit = min(gain/(n+2), recent)
            if n >= 3 and paired > 0 and merit > best:
                method, best = name, merit
        distribution_now = predictions.get(method, {})
        numbers = {}
        for token, probability in distribution_now.items():
            effect = json.loads(token)
            if isinstance(effect, list):
                for i, value in enumerate(effect[:8]):
                    if type(value) in (int, float):
                        total, weight = numbers.get(i, (0.,0.))
                        numbers[i] = total+probability*value, weight+probability
        self.report = dict(status=self.status, origin=self.focus['origin'] if self.focus else None,
                           variants=self.variants, steps=len(self.routes.get(action, (0.,()))[1]),
                           method=method if predictions else 'none', advantage=best,
                           numeric=[[i, total/weight, weight] for i,(total,weight) in numbers.items()])
        self.pending = (item['id'], action, method, predictions)

    def settle(self, decision, effect):
        if not self.pending or decision != self.pending[0]:
            return
        _, action, method, predictions = self.pending
        token = json.dumps(effect, separators=(',', ':'))
        losses = {name: loss(p, token) for name, p in predictions.items()}
        # Compare each committed forecast to both action-only and the
        # previous, simpler model on this same observed result.
        previous = losses.get('action')
        for name, error in losses.items():
            gain = losses['action'] - error
            self.db.execute("""INSERT INTO study_methods VALUES(?,?,1,?,?,?)
                ON CONFLICT(action,method) DO UPDATE SET trials=trials+1,
                gain=gain+excluded.gain,recent=.95*recent+excluded.recent,
                paired=paired+excluded.paired""", (action, name, gain, .05*gain, previous-error))
            previous = error
        for key, (full, reduced) in self.omitted.items():
            gain = loss(reduced, token) - loss(full, token)
            share = 1/len(self.omitted)
            self.db.execute("""INSERT INTO study_credit VALUES(?,?,?,?,?)
                ON CONFLICT(action,cue) DO UPDATE SET mass=.98*mass+excluded.mass,
                gain=.98*gain+excluded.gain,decision=excluded.decision""",
                (action, key, share, share*gain, decision))
        row = dict(scene=self.scene, history=self.history, effect=token)
        self.db.execute('INSERT INTO study_log VALUES(?,?,?,?,?,?,?,?,?)',
                        (decision, self.site, action, self.stamp, self.assigned, self.boundary,
                         losses.get(method), token, json.dumps(row)))
        self.db.execute('DELETE FROM study_break')
        if self.status == 'attempted':
            self.focus = None
        self.db.execute('INSERT OR REPLACE INTO study_focus VALUES(1,?)', (json.dumps(self.focus),))
        self.db.execute('DELETE FROM study_log WHERE decision <= (SELECT decision FROM study_log ORDER BY decision DESC LIMIT 1 OFFSET 1024)')
        self.db.execute('DELETE FROM study_credit WHERE decision < (SELECT min(decision) FROM study_log)')
        self.pending = None
        self.boundary = False
