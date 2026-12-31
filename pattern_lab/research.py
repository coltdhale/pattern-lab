"""Independent playground researchers. Central owns the budget and the action.

Only real events enter the three private experience stores. Imagined episodes
can propose a forecast, never a grade, a reward, or a synthetic observation.
"""
from collections import Counter, defaultdict
import json
import math

from .live_features import identity
from .live_intentions import anchor
from .embodiment import embodied


ROLES = ('observer', 'experimental', 'creative')
METHODS = {'observer': ('local', 'short', 'long'),
           'experimental': ('sample', 'branch', 'replica'),
           'creative': ('analogy', 'reverse', 'splice')}
DISCOUNT = .9
DEPTH = 4


def clip(x):
    return max(-1., min(1., x))


def mean(values):
    return sum(values)/len(values)


def append(rows, value, limit):
    rows.append(value)
    del rows[:-limit]


def quality(row):
    n, total, recent = row
    return min(total/(4+n), recent) if n >= 5 else 0.


def update(record, key, gain):
    n, total, recent = record.get(key, (0, 0., 0.))
    record[key] = [n+1, total+gain, .9*recent+.1*gain]


def choose_method(scores, methods):
    """Exploration selects a computation, never a physical action."""
    def value(name):
        row = scores.get(name, (0, 0., 0.))
        return quality(row)
    return max(methods, key=value)


class Observer:
    """Retain outcomes with preceding controls at several scales."""
    def __init__(self, data):
        self.memory = data.setdefault('cases', [])

    def predict(self, method, site, history, menu, assigned):
        span = {'local': 0, 'short': 4, 'long': 32}[method]
        context = set(history[-span:]) if span else set()
        sums = defaultdict(float)
        weights = Counter()
        for age, (place, action, prior, task, target) in enumerate(reversed(self.memory)):
            if task != assigned or action not in menu:
                continue
            overlap = 0.
            if span and context:
                cues = set(prior[-span:])
                overlap = len(cues & context)/len(cues | context)
            weight = (1 + 3*(place == site)) * (1 + 4*overlap)**2 / (1 + age/64)
            sums[action] += weight*target
            weights[action] += weight
        return {a: sums[a]/w for a,w in weights.items()}

    def learn(self, row, target):
        append(self.memory, [row['site'], row['action'], row['history'], row['task'], target], 512)


class Experimental:
    """Learn a graph of action consequences, including actual terminal edges."""
    def __init__(self, data):
        self.data = data
        self.memory = data.setdefault('edges', [])
        self.replica = data.setdefault('replica', [])
        self.frames = data.setdefault('frames', [])

    def predict(self, method, site, history, menu, assigned):
        if method == 'replica':
            if assigned:
                return {}
            estimates = defaultdict(list)
            for place, action, target in self.replica:
                if place == site and action in menu:
                    estimates[action].append(target)
            return {a: mean(v) for a,v in estimates.items()}
        graph = defaultdict(lambda: defaultdict(list))
        for start, action, end, task, reward, terminal in self.memory:
            if assigned == task:
                graph[start][action].append((end, reward, terminal))
        # Two competing world models. Use the most recent successor or
        # marginalize across several. Hypothetical updates stay in this call.
        values = {}
        for depth in range(DEPTH):
            layer = {}
            for start, controls in graph.items():
                for action, outcomes in controls.items():
                    estimates = []
                    for end, reward, terminal in outcomes[-(1 if method == 'sample' else 8):]:
                        tail = values.get(end, 0.)
                        if assigned:
                            estimates.append(reward if terminal else tail)
                        else:
                            estimates.append(reward + DISCOUNT * tail)
                    layer[start, action] = mean(estimates)
            values = {s:max(layer[s,a] for a in graph[s]) for s in graph}
        divisor = 1 if assigned else sum(DISCOUNT**i for i in range(DEPTH))
        return {a:layer[site,a]/divisor for a in menu if (site,a) in layer}

    def link(self, previous, site):
        append(self.memory, [previous['site'], previous['action'], site, previous['task'],
                             previous['reward'], previous['terminal']], 1024)


class Creative:
    """Recombine fragments from *different* encounters around an action.

    A shared pivot lets two sequences meet even when the places differ.
    Novelty ranks proposals within the idea archive, never real rewards.
    """
    def __init__(self, data):
        self.data = data
        self.memory = data.setdefault('motifs', [])
        self.archive = data.setdefault('ideas', [])

    def generate(self, method, site, history, menu, assigned):
        if not history:
            return {}, None
        pivot = history[-1]
        remote = [(p,a,y) for s,p,a,t,y in self.memory if t == assigned and s != site]
        bridges = Counter(a for p,a,_ in remote if p == pivot)
        ideas = defaultdict(list)
        for before, after, value in remote:
            if method == 'analogy' and before == pivot:
                ideas[after].append(value)
            elif method == 'reverse' and after == pivot:
                ideas[before].append(value)
            elif method == 'splice' and before != pivot and before in bridges:
                # Contract pivot -> intermediate -> action into an untested
                # shortcut. No observation of the shortcut is assumed.
                ideas[after].append(value)
        forecasts = {a:mean(v) for a,v in ideas.items() if a in menu}
        known = Counter(a for s,p,a,t,y in self.memory
                        if t == assigned and s == site and p == pivot)
        options = []
        for action, estimate in forecasts.items():
            key = identity([site, pivot, action, method, assigned])[:16]
            if key in self.archive:
                continue
            novelty = 1/math.sqrt(1+known[action])
            support = len(ideas[action])
            options.append((novelty*support/(support+2), action, key))
        if not options:
            return forecasts, None
        score, action, key = max(options)
        append(self.archive, key, 256)
        return forecasts, dict(method=method, action=action, novelty=score)

    def learn(self, row, target):
        if row['history']:
            append(self.memory, [row['site'], row['history'][-1], row['action'],
                                 row['task'], target], 768)


class Research:
    """Central KEV delegates questions, verifies forecasts and can revoke trust."""
    def __init__(self, db, mode):
        self.mode = mode
        self.db = db
        db.execute('CREATE TABLE IF NOT EXISTS research_memory (role TEXT PRIMARY KEY, body TEXT)')
        data = {k:json.loads(v) for k,v in db.execute('SELECT role,body FROM research_memory')}
        self.data = {k:data.get(k,{}) for k in ('central', *ROLES)}
        self.central = self.data['central']
        self.models = dict(observer=Observer(self.data['observer']),
                           experimental=Experimental(self.data['experimental']),
                           creative=Creative(self.data['creative']))
        self.history = self.central.setdefault('history', [])
        self.pending = self.central.setdefault('pending', [])
        self.jobs = self.central.setdefault('jobs', {})
        self.merge = self.central.setdefault('accepted', {})
        self.count = self.central.get('count', 0)
        self.issued = None
        self.reset_next = self.central.pop('gap',False)

    def save(self):
        self.central['count'] = self.count
        self.db.executemany('INSERT OR REPLACE INTO research_memory VALUES (?,?)',
                            ((k,json.dumps(v,separators=(',', ':'))) for k,v in self.data.items()))

    def begin(self, inputs):
        self.inputs = inputs
        self.task = bool(inputs.get('goal'))
        self.site = anchor(inputs)[:16]
        old = self.central.pop('previous', None)
        if (self.reset_next or inputs.get('reset_context') or not old or self.task != old['task']
                or old['terminal']):
            self.history.clear()
            if old and old['task'] and not old['terminal']:
                self.pending.clear()
            if not self.task:
                self.flush(False)
        else:
            self.models['experimental'].link(old, self.site)
            if not self.task:
                # These two observations really were consecutive. Store a
                # separate transition library for the disposable students.
                append(self.models['experimental'].frames,
                       [old['inputs'],old['action'],old['effect'],inputs], 512)
        if self.task and self.pending and not self.pending[0]['task']:
            self.flush(False)
        self.reset_next = False
        self.scope = 'assigned' if self.task else ('embodied' if embodied(inputs) else 'free')
        # Central chooses which researcher compares competing methods this
        # turn. Each of the other researchers runs its own current champion.
        workload = self.jobs.setdefault(self.scope, {})
        allocated = self.central.setdefault('allocated', {}).setdefault(self.scope, {})
        # Include unanswered jobs in the budget so an open task cannot
        # monopolize the lead assignment for its entire duration.
        def priority(role):
            evidence = workload.get(role, (0, 0., 0.))
            return quality(evidence) + math.sqrt(math.log(2+sum(allocated.values()))/
                                                 (1+allocated.get(role, 0)))
        self.lead = max(ROLES, key=priority)
        if self.scope == 'embodied':
            # Reserve occasional comparison time even when a single researcher
            # has accumulated a large advantage over the others.
            ages = self.central.setdefault('body_wait', dict.fromkeys(ROLES, 0))
            oldest = max(ROLES, key=ages.get)
            if ages[oldest] >= 9:
                self.lead = oldest
            for role in ROLES:
                ages[role] = 0 if role == self.lead else ages[role]+1
        allocated[self.lead] = allocated.get(self.lead, 0)+1
        self.predictions = {}
        self.idea = None
        self.champions = {}
        menu = inputs['actions']
        for role, model in self.models.items():
            scores = self.data[role].setdefault(self.scope, {})
            methods = METHODS[role]
            best = choose_method(scores, methods)
            self.champions[role] = best
            selected = list(methods) if self.lead == role else [best]
            # A replay hypothesis may recur only rarely. Grade it on every
            # matching encounter, including when another method holds the vote.
            if role == 'experimental' and model.replica and 'replica' not in selected:
                selected.append('replica')
            for method in selected:
                args = (method,self.site,self.history,menu,self.task)
                if role == 'creative':
                    forecasts, idea = model.generate(*args)
                    if idea and (not self.idea or idea['novelty'] > self.idea['novelty']):
                        self.idea = idea
                else:
                    forecasts = model.predict(*args)
                self.predictions[role+'/'+method] = forecasts

    def adjust(self, scores):
        """Single bounded vote, with the original tie break and probes intact."""
        self.base = {a:clip(row['completion'] if self.task else
                           row['value']/sum(DISCOUNT**i for i in range(DEPTH)))
                     for a,row in scores.items()}
        self.original = {a:row['score'] for a,row in scores.items()}
        accepted = self.merge.get(self.scope, {})
        for action, row in scores.items():
            vote = weight = 0.
            for key, forecasts in self.predictions.items():
                role, method = key.split('/')
                if method == self.champions[role] and action in forecasts and key in accepted:
                    strength = min(1., accepted[key])
                    vote += strength * (forecasts[action]-self.base[action])
                    weight += strength
            row['research'] = .12*clip(vote/(1+weight)) if self.mode == 'active' else 0.
            row['score'] += row['research']

    def commit(self, action, plan):
        if self.idea and not self.task and self.idea['action'] != action:
            append(self.central.setdefault('questions', []), [self.site,self.idea['action'],action], 64)
        self.issued = dict(task=self.task, scope=self.scope, site=self.site, action=action,
                           history=list(self.history), base=self.base[action], lead=self.lead,
                           predictions={k:f[action] for k,f in self.predictions.items() if action in f})
        return dict(lead=self.lead, rehearsal=self.central.pop('rehearsal', None), base=self.base[action], predicted=self.issued['predictions'],
                    gains={role+'/'+m:list(row) for role in ROLES
                           for m,row in self.data[role][self.scope].items()},
                    capacity=bool(self.central.get('capacity_skip')),
                    methods=list(self.champions.values()), idea=self.idea,
                    forecasts=len(self.issued['predictions']),
                    accepted=list(self.merge.get(self.scope, {})),
                    changed=self.original[action] < max(self.original.values()) and
                            plan[action]['score'] >= max(v['score'] for v in plan.values()),
                    replicas=self.central.get('replicas', 0),
                    imagined=self.central.get('imagined', 0),
                    discoveries=self.central.get('discoveries', 0),
                    failures=self.central.get('failures', 0))

    def observe(self, effect, reward, success):
        if not self.issued:
            return
        row, self.issued = self.issued, None
        self.count += 1
        terminal = self.task and success is not None
        row.update(reward=reward, terminal=terminal)
        self.central['previous'] = dict(site=self.site, task=self.task, action=row['action'],
                                       reward=reward, terminal=terminal, inputs=self.inputs, effect=effect)
        append(self.history, row['action'], 32)
        append(self.pending, row, 128)
        if terminal:
            self.models['experimental'].link(row, None)
            self.flush(True)
        elif not self.task and len(self.pending) == DEPTH:
            self.flush(False)

    def flush(self, terminal):
        if not self.pending:
            return
        if terminal:
            rows = list(self.pending)
            target = rows[-1]['reward']
        elif len(self.pending) == DEPTH and not self.pending[0]['task']:
            rows = self.pending[:1]
            target = sum(r['reward']*DISCOUNT**i for i,r in enumerate(self.pending))/sum(
                DISCOUNT**i for i in range(DEPTH))
        else:
            # A reset or assignment censors an incomplete free forecast.
            self.pending.clear()
            return
        del self.pending[:len(rows)]
        scope = 'assigned' if terminal else rows[0].get('scope','free')
        # One terminal gives at most one unit of evidence to each method.
        gains = defaultdict(list)
        jobs = defaultdict(list)
        for row in rows:
            self.models['observer'].learn(row, target)
            self.models['creative'].learn(row, target)
            lead = row['lead']
            measured = []
            for key, forecast in row['predictions'].items():
                gain = (row['base']-target)**2 - (forecast-target)**2
                gains[key].append(gain)
                if key.startswith(lead+'/'):
                    measured.append(gain)
            jobs[lead].append(mean(measured) if measured else 0.)
        for lead, values in jobs.items():
            update(self.jobs.setdefault(scope, {}), lead, mean(values))
        for key, values in gains.items():
            role, method = key.split('/')
            scores = self.data[role].setdefault(scope, {})
            update(scores, method, mean(values))
            # Promotion and withdrawal use subsequent real outcomes. A
            # simulated victory cannot insert itself in this registry.
            trusted = self.merge.setdefault(scope, {})
            gain = quality(scores[method])
            if gain > 0:
                trusted[key] = 4*gain
            else:
                trusted.pop(key, None)
