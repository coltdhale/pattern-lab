"""Optional recall of unfinished predictions. No task labels or reward inputs."""
from collections import Counter, defaultdict
from heapq import heappop, heappush
import json
import math

from .advisory import evolve
from .live_features import identity
from .live_intentions import anchor
from .opportunity_age import OpportunityAge
from .study_review import StudyReview
from .prospective import Prospective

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


def field_forecasts(rows, scene, distribution_now):
    """Predict each numeric result from past observations of this control.

    A useful cue for one result field can be unrelated to the other fields.
    Compare conditional means with an unconditional mean, leaving each
    historical outcome out of its own prediction. Keep the joint model
    when neither group has enough support or the split adds no information.
    """
    numbers = {}
    for token, probability in distribution_now.items():
        effect = json.loads(token)
        if isinstance(effect, list):
            for i, value in enumerate(effect[:8]):
                if type(value) in (int, float):
                    total, weight = numbers.get(i, (0., 0.))
                    numbers[i] = total+probability*value, weight+probability
    if not numbers:
        return []
    history = [(set(row['scene']), json.loads(row['effect'])) for row in rows]
    result = []
    for i, (total, weight) in numbers.items():
        mean = total/weight
        samples = [(keys, effect[i]) for keys, effect in history
                   if isinstance(effect, list) and len(effect)>i and type(effect[i]) in (int, float)]
        n = len(samples)
        if n >= 4:
            average = sum(y for _, y in samples)/n
            baseline = sum((y-average)**2 for _, y in samples)*(n/(n-1))**2
            best, values = 0., []
            for cue in sorted(set().union(*(keys for keys, _ in samples))):
                groups = ([], [])
                for keys, value in samples:
                    groups[cue in keys].append(value)
                if min(map(len, groups)) < 2:
                    continue
                means = [sum(g)/len(g) for g in groups]
                error = sum(sum((y-m)**2 for y in g)*(len(g)/(len(g)-1))**2
                            for g, m in zip(groups, means))
                if error >= baseline:
                    continue
                if baseline-error > best:
                    best, values = baseline-error, []
                if baseline-error == best:
                    values.append(means[cue in scene])
            if values:
                mean += (best/baseline) * (sum(values)/len(values)-mean)
        result.append([i, mean, weight])
    return result


def forecast(rows, scene, history, trust, only=None):
    """Each longer model can see only earlier encounters inside its window."""
    if not rows:
        return {}
    weights = [1/(1+row.get('rank', i)/16) for i,row in enumerate(rows)]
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


def supported_paths(graph, start, budget):
    """Rank questions by the same transition evidence used to score their routes."""
    frontier = [(-1., (), start)]
    paths, support = {}, {}
    while frontier and len(paths) < 2*budget:
        cost, path, site = heappop(frontier)
        if site in paths:
            continue
        paths[site], support[site] = path, -cost
        if len(path) >= min(15, budget):
            continue
        for action, move in graph.get(site, {}).items():
            for dest, probability in move['outcomes'].items():
                if dest not in paths and probability > 0:
                    heappush(frontier, (cost*.9*probability, path+(action,), dest))
    return paths, support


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
        self.windows = OpportunityAge(db)
        self.review = StudyReview(db)
        self.future = Prospective(db)
        saved = db.execute('SELECT body FROM study_focus WHERE id=1').fetchone()
        self.focus = json.loads(saved[0]) if saved else None
        self.pending = None
        self.report = None
        self.boundary = bool(db.execute('SELECT 1 FROM study_break').fetchone())

    def reset(self):
        self.windows.reset()
        self.review.reset()
        self.future.reset()
        self.focus = self.pending = self.report = None
        self.boundary = True
        self.db.execute('DELETE FROM study_focus')
        self.db.execute('INSERT OR IGNORE INTO study_break VALUES(1)')

    def prepare(self, item, inferred, budget, active=False, readings=False):
        self.site = anchor(item)
        self.stamp = item['timing']['active']
        self.exposure = self.windows.observe(self.site, item['actions'], self.stamp, item['tick'])
        self.scene = [identity(s)[:16] for s in sorted(set(item.get('symbols') or ()) - set(inferred))[:24]]
        self.scene.append(self.site)
        if readings:
            self.scene.extend(identity(['level', i, min(15, int(x*16))])[:16]
                              for i,x in enumerate(item.get('sensors') or ()))
        self.history = []
        self.routes = {}
        self.variants = 0
        self.assigned = bool(item.get('goal'))
        self.scope = identity(item.get('goal'))
        self.status = 'occupied' if self.assigned else 'exploring'
        self.evidence = self.review.evidence()
        self.preference = self.review.preference()
        self.reopened = False
        self.eligible = self.reachable = self.reviewed = 0
        last = self.db.execute('SELECT body FROM study_log ORDER BY decision DESC LIMIT 1').fetchone()
        self.ordinal = 1 + (json.loads(last[0]).get('ordinal', 0) if last else 0)
        # Only a physical discontinuity breaks an observed transition.
        # Assignments change the purpose of a trip, not the path taken.
        broken = self.boundary
        rows = self.db.execute('SELECT decision,site,action,stamp,boundary,error,token FROM study_log ORDER BY decision DESC LIMIT 1024')
        visits, stalls = Counter(), Counter()
        self.local_visits = visits, stalls
        edges = defaultdict(Counter)
        errors = defaultdict(list)
        later = self.site
        recent = not self.boundary
        for age, (decision, site, action, stamp, boundary, error, token) in enumerate(rows, 1):
            if site == self.site and recent:
                visits[action] += 1
                # A repeated no-effect attempt at the same position should
                # relinquish its lead. Successful steps remain available.
                if age <= 16 and site == later and token == 'null':
                    stalls[action] += 1
            if recent and age <= 64 and site == self.site:
                delay = int(max(0., self.stamp-stamp)).bit_length()
                self.history.append((age, identity([action, token, delay])[:20]))
            if not broken:
                edges[site, action][later] += 1
            if error is not None:
                errors[site, action].append((error, decision))
            later = site
            broken = boundary
            recent = recent and not boundary
        # Freeze every legal alternative before central selection.
        self.forecasts = {action:self._predict(action) for action in item['actions']}
        self.future.prepare(self.scope, self.site,
            {a:(predictions.get(method, {}), numeric)
             for a, (_, _, predictions, method, _, numeric) in self.forecasts.items()}, active)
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
        paths, support = supported_paths(graph, self.site, budget)
        candidates = {key: p * support[key[0]] for key,p in priorities.items()
                      if key[0] in paths and key[1] in graph[key[0]]}
        self.eligible, self.reachable = len(priorities), len(candidates)
        if self.assigned and self.focus:
            # Work can resolve a question incidentally. Preserve the
            # suspended plan until the outcome has actually arrived.
            self.status = 'suspended'
            return {}
        revised = self.review.reconsider(graph, candidates, self.site, evaluate, alternatives)
        self.reviewed = len(revised)
        if self.focus:
            previous = tuple(self.focus['key'])
            # Reconsider a commitment if newer evidence strongly favors
            # another question. Small fluctuations should not reset a plan.
            rival = max(candidates.values(), default=0.)
            switch = rival > candidates.get(previous, 0.) * (1.25 + .25*self.preference)
            if self.focus['left'] <= 0 or previous not in candidates or switch:
                self.status = 'expired' if self.focus['left'] <= 0 else 'reconsidered'
                self.focus['blocked'] = previous not in candidates
                self.review.remember(self.focus, item['id'])
                candidates.pop(previous, None)
                self.focus = None
        if not self.focus and candidates:
            target = max(candidates, key=candidates.get)
            self.reopened = target in revised
            origin = revised[target][0]['origin'] if self.reopened else errors[target][0][1]
            self.review.forget(target)
            lifetime = round((2*len(paths[target[0]])+4)*(1+.5*self.preference))
            self.focus = dict(key=list(target), left=lifetime, origin=origin,
                              path=paths[target[0]] + (target[1],), start=self.site)
            if self.assigned:
                model = dict(graph)
                model[target[0]] = dict(graph[target[0]])
                model[target[0]][target[1]] = dict(terminal=1., outcomes={})
                self.focus['probability'] = evaluate(model, self.site, self.focus['path'])
            self.status = 'proposed'
        if self.assigned:
            self.status = 'suspended' if self.focus else 'occupied'
            return {}
        if not self.focus:
            return {}
        target = tuple(self.focus['key'])
        site, action = target
        graph[site][action] = dict(terminal=1., outcomes={})
        direct = paths[site] + (action,)
        seeds = [direct]
        if target in revised and revised[target][1]:
            seeds.append(revised[target][1])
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
                score *= 1 + .5*self.preference
                if score > self.routes.get(path[0], (0.,))[0]:
                    self.routes[path[0]] = (score, path)
        if self.routes:
            _, path = max(self.routes.values())
            self.focus.update(start=self.site, path=path, probability=evaluate(graph, self.site, path))
        self.focus['left'] -= 1
        return {a: (score, site, action) for a, (score, _) in self.routes.items()}

    def _predict(self, action):
        rows = [json.loads(data) for data, in self.db.execute(
            'SELECT body FROM study_log WHERE action=? ORDER BY decision DESC LIMIT 128', (action,))]
        # Omitting a group must not make older observations more recent.
        for rank, row in enumerate(rows):
            row['rank'] = rank
        keys = sorted({key for _, key in self.history})
        trust = {}
        if keys:
            marks = ','.join('?' for _ in keys)
            for key, mass, total in self.db.execute(
                    f'SELECT cue,mass,gain FROM study_credit WHERE action=? AND cue IN ({marks})',
                    (action, *keys)):
                trust[key] = max(.1, 1 + total/(1+mass))
        predictions = forecast(rows, self.scene, self.history, trust)
        ratings = {name: (count, gain, recent, paired) for name,count,gain,recent,paired in self.db.execute(
            'SELECT method,trials,gain,recent,paired FROM study_methods WHERE action=?', (action,))}
        method, best = 'action', 0.
        for name in predictions:
            n, gain, recent, paired = ratings.get(name, (0,0.,0.,0.))
            merit = min(gain/(n+2), recent)
            if n >= 3 and paired > 0 and merit > best:
                method, best = name, merit
        numeric = field_forecasts(rows, self.scene, predictions.get(method, {}))
        return rows, trust, predictions, method, best, numeric

    def commit(self, item, action):
        if self.focus and not self.assigned:
            if self.focus['key'] == [self.site, action]:
                self.status = 'attempted'
            elif action not in self.routes:
                self.status = 'deferred'
            elif self.status != 'proposed':
                self.status = 'continued'
        rows, trust, predictions, method, best, numeric = self.forecasts[action]
        prospective = self.future.commit(item['id'], action)
        self.forecasts = {}
        # Hold the chosen control and other cues fixed. Sample across the
        # span, including the oldest distinct encounter in the window.
        self.omitted = {}
        if method.isdigit():
            width = int(method)
            cues = list(dict.fromkeys(key for age,key in self.history if age <= width))
            for i in sorted({round(j*(len(cues)-1)/3) for j in range(4)}):
                cue = cues[i]
                reduced = [(age,key) for age,key in self.history if key != cue]
                partial = forecast(rows, self.scene, reduced, trust, only=width)
                self.omitted[cue] = (predictions[str(width)], partial.get(str(width), partial['visible']))
        self.source = ('assigned' if self.assigned else
                       'pursuit' if action in self.routes else 'explore')
        if rows:
            def predict(sample):
                if method == 'action':
                    return distribution(sample, [1/(1+row['rank']/16) for row in sample])
                width = int(method) if method.isdigit() else 0
                return forecast(sample, self.scene, self.history, trust, only=width)[method]
            self.review.compare(rows, self.ordinal, self.scope, predict)
        activity = ('occupied' if self.assigned else
                    'investigating' if self.status == 'attempted' else
                    'planning' if self.routes else 'exploring')
        self.report = dict(status=self.status, origin=self.focus['origin'] if self.focus else None,
                           activity=activity, source=self.source, eligible=self.eligible,
                           reachable=self.reachable, revised=self.reviewed, reopened=self.reopened,
                           preference=self.preference, evidence=self.evidence,
                           variants=self.variants, steps=len(self.routes.get(action, (0.,()))[1]),
                           method=method if predictions else 'none', advantage=best,
                           numeric=numeric, prospective=prospective)
        self.pending = (item['id'], action, method, predictions)

    def settle(self, decision, effect):
        if not self.pending or decision != self.pending[0]:
            return
        _, action, method, predictions = self.pending
        token = json.dumps(effect, separators=(',', ':'))
        self.windows.record(action)
        self.review.settle(token, loss)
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
        row = dict(scene=self.scene, history=self.history, effect=token,
                   ordinal=self.ordinal, source=self.source, scope=self.scope)
        self.db.execute('INSERT INTO study_log VALUES(?,?,?,?,?,?,?,?,?)',
                        (decision, self.site, action, self.stamp, self.assigned, self.boundary,
                         losses.get(method), token, json.dumps(row)))
        self.db.execute('DELETE FROM study_break')
        if self.status == 'attempted' or (self.assigned and self.focus
                                         and self.focus['key'] == [self.site, action]):
            self.focus = None
        self.db.execute('INSERT OR REPLACE INTO study_focus VALUES(1,?)', (json.dumps(self.focus),))
        self.db.execute('DELETE FROM study_log WHERE decision <= (SELECT decision FROM study_log ORDER BY decision DESC LIMIT 1 OFFSET 1024)')
        self.db.execute('DELETE FROM study_credit WHERE decision < (SELECT min(decision) FROM study_log)')
        self.pending = None
        self.boundary = False
