"""Experimental online competition between observations and arithmetic trees.

Only data enters the expression evaluator. No code, names of world objects,
task-specific cues or actions are part of its instruction set.
"""
from itertools import combinations
import json
import math
import random

from .live_arithmetic import LiveArithmetic, expression, complexity, freeze
from .live_features import Firing
from .elapsed import scale


def fields(symbols):
    groups = {}
    for token in symbols or ():
        key, sep, value = token.partition('/')
        if sep:
            groups.setdefault(key, []).append(value)
    return {k: tuple(sorted(v)) for k,v in groups.items()}


def relations(symbols):
    """Shared roles can match on values never encountered while learning."""
    parts = fields(symbols)
    for a, b in combinations(sorted(parts)[:16], 2):
        test = 'equal' if parts[a] == parts[b] else 'different'
        yield Firing(f'relation/{test}/{a}/{b}', 'comparison')


def key(data):
    return json.dumps(data, separators=(',',':'), allow_nan=False)


def put(mapping, name, value, limit):
    mapping.pop(name, None)
    mapping[name] = value
    if len(mapping) > limit:
        del mapping[next(iter(mapping))]


class ContextBank:
    """Each available clue predicts the last effect seen in its own context."""

    def __init__(self, data, timed=False):
        self.data = data
        self.timed = timed
        self.history = data.setdefault('history', {})
        self.models = data.setdefault('models', {})
        self.scores = data.setdefault('scores', {})

    def prepare(self, item, options):
        self.fields = {'position':item.get('sensors'), 'past':self.data.get('last'), 'any':None}
        self.fields.update(('field/'+k,v) for k,v in fields(item.get('symbols')).items())
        self.fields.update(('past/'+k,v) for k,v in self.history.items())
        # A time feature is derived from local observation channels, never
        # from transaction IDs, world ticks or an assessor's completion key.
        self.clock = None
        if self.timed and item.get('timing') and len(item.get('sensors') or []) >= 2:
            position = key([item['stream'], *item['sensors'][:2]])
            now = item['timing']['active']
            self.clock = position, now
            past = self.data.get('clocks', {}).get(position, {})
            for op, at in past.items():
                if now >= at:
                    self.fields['elapsed/'+op] = scale(now-at)
        self.issued = {}
        for action in options:
            estimates = []
            for label, value in self.fields.items():
                ident = key([action,label,value])
                if ident in self.models:
                    hits, n, fast, slow = self.scores.get(key([action,label]), [0,0,.5,.5])
                    estimates.append(((hits+1)/(n+2), label, self.models[ident], n, fast, slow))
            self.issued[action] = sorted(estimates, key=lambda e: -e[0])

    def learn(self, action, effect, baseline):
        candidates = self.issued[action]
        if self.clock:
            position, now = self.clock
            clocks = self.data.setdefault('clocks', {})
            local = clocks.get(position, {})
            put(local, action, now, 32)
            put(clocks, position, local, 256)
        for _, label, guess, *_ in candidates:
            name = key([action,label])
            hits,n,fast,slow = self.scores.get(name,[0,0,.5,.5])
            error = int(guess != effect)
            put(self.scores, name, [hits+1-error,n+1,fast+.5*(error-fast),slow+.1*(error-slow)], 2048)
        for label,value in self.fields.items():
            put(self.models,key([action,label,value]),effect,8192)
        self.data['last'] = effect
        if effect:
            put(self.history,str(effect[0]),effect,32)
        if not candidates:
            return dict(baseline, clue=None, comparison={})
        _, label, expected, *_ = candidates[0]
        hits,n,fast,slow = self.scores[key([action,label])]
        both = baseline['correct'] is not None
        correct = expected == effect
        return dict(clue=label, expected=expected, correct=correct, trials=n, hits=hits,
                    progress=round(max(0.,slow-fast)*(1-fast)*n/(n+2),5),
                    comparison=dict(paired=both, previous_match=both and baseline['correct'],
                                    context_match=both and correct))


# Arithmetic leaves are observations and existing planner estimates. Their
# weights, interactions and signs are learned separately in each scope.
SIGNALS = ('score','utility','exploration','completion','progress','repeats',
           'planning_work','novelty','uncertainty','learning','recent_use')


def evaluate(tree, vector):
    if isinstance(tree, int):
        return vector[tree]
    op, left, right = tree
    a, b = evaluate(left, vector), evaluate(right, vector)
    if a is None or b is None:
        return None
    if op == 'add':
        result = a+b
    elif op == 'subtract':
        result = a-b
    elif op == 'multiply':
        result = a*b
    elif op == 'divide':
        if abs(b) < 1e-8:
            return None
        result = a/b
    else:
        raise ValueError('Unknown arithmetic operation')
    return result if math.isfinite(result) and abs(result) <= 1e6 else None


def describe(tree):
    if isinstance(tree,int):
        return SIGNALS[tree]
    op, left, right = tree
    return f"({describe(left)} {dict(add='+',subtract='-',multiply='*',divide='/')[op]} {describe(right)})"


def unit(tree):
    return dict(tree=tree, n=0, x=0., y=0., xx=0., xy=0., gain=0.)


def slope(u):
    return (u['xy'] - u['x']*u['y']/(1+u['n'])) / (1+u['xx'] - u['x']**2/(1+u['n']))


def weight(u):
    return max(0.,u['gain'])/(1+complexity(u['tree']))


class FormulaBank:
    """Grow and prune expressions using future return prediction errors."""

    def __init__(self, data):
        self.data = data
        self.units = data.setdefault('units', {str(i):unit(i) for i in range(len(SIGNALS))})
        for u in self.units.values():
            u['tree'] = freeze(u['tree'])
        self.count = data.setdefault('count', {})
        self.total = data.setdefault('total', [0.,0])
        self.pending = data.setdefault('pending', {})

    def evolve(self, resources):
        # No changes to a population while a trajectory awaits real feedback.
        if self.pending:
            return
        cap = min(128, max(1, resources['retention']))
        budget = min(16,resources['arithmetic'])
        number = self.count.get('round',0)
        self.count['round'] = number+1
        rng = random.Random(number)
        composites = [k for k,u in self.units.items() if not isinstance(u['tree'],int)]
        mature = sorted((k for k in composites if self.units[k]['n'] >= math.sqrt(cap)),
                        key=lambda k:(weight(self.units[k]),-self.units[k]['n']))
        while len(composites) >= cap and mature:
            loser = mature.pop(0)
            del self.units[loser]
            composites.remove(loser)
            self.count['retired'] = self.count.get('retired',0)+1
        if len(composites) >= cap:
            return
        # Mix retained structures with fresh operands. No fixed library of
        # candidate formulas. Trees remain valid when a parent is retired.
        parents = [u['tree'] for u in self.units.values()]
        strong = [u['tree'] for u in self.units.values() if weight(u)>0]
        for _ in range(budget):
            a = rng.choice(strong or parents)
            b = rng.choice(parents)
            if a == b or 1+complexity(a)+complexity(b)>budget:
                continue
            tree = expression(rng.choice(LiveArithmetic.operations), a, b)
            name = key(tree)
            if name not in self.units:
                self.units[name] = unit(tree)
                self.count['created'] = self.count.get('created',0)+1
                return

    def predict(self, features):
        base = self.total[0]/(1+self.total[1])
        vector = [features[name] for name in SIGNALS]
        forecast = {}
        vote = mass = 0.
        for name,u in self.units.items():
            value = evaluate(u['tree'],vector)
            if value is None:
                continue
            x = value/(1+abs(value))
            estimate = max(-1.,min(1.,base+slope(u)*(x-u['x']/(1+u['n']))))
            forecast[name] = [x, estimate]
            w = weight(u)
            vote += w*estimate
            mass += w
        # The original planner has one vote. Expressions earn their share
        # from improvement over the scope's running return estimate.
        return (features['score'] + vote)/(1+mass), [base,forecast]

    def without_compositions(self, score, receipt):
        """Diagnostic only. Remove the votes of trees and keep learned raw weights."""
        mass = 1.
        for name, (_,estimate) in receipt[1].items():
            u = self.units[name]
            if isinstance(u['tree'],int):
                w = weight(u)
                score += w * estimate
                mass += w
        return score/mass

    def settle(self, receipt, outcome):
        base, forecast = receipt
        # The formulas and baseline were frozen before the action. Score
        # only the action actually taken, even if other scores looked good.
        for name,(x,estimate) in forecast.items():
            u = self.units[name]
            u['gain'] = .98*u['gain'] + (outcome-base)**2 - (outcome-estimate)**2
            for k, sample in [('n',1),('x',x),('y',outcome),('xx',x*x),('xy',x*outcome)]:
                u[k] = .98*u[k]+sample
        self.total[0] = .98*self.total[0] + outcome
        self.total[1] = .98*self.total[1] + 1
        self.count['settled'] = self.count.get('settled',0)+1


class Direction:
    """One experimental controller per resident, with separate reward scopes."""

    def __init__(self, db, adaptive, delayed=False, timed=False):
        self.db = db
        self.adaptive = adaptive
        db.execute('CREATE TABLE IF NOT EXISTS direction_state (id INTEGER PRIMARY KEY, body TEXT)')
        row = db.execute('SELECT body FROM direction_state WHERE id=1').fetchone()
        self.data = json.loads(row[0]) if row else {}
        self.context = ContextBank(self.data.setdefault('context',{}), timed)
        self.banks = {k:FormulaBank(v) for k,v in self.data.setdefault('banks',{}).items()}
        self.bank = None
        self.delayed = Consequences(self.data.setdefault('delayed',{})) if delayed else None

    def save(self):
        self.db.execute('INSERT OR REPLACE INTO direction_state VALUES (1,?)',(key(self.data),))

    def prepare(self, item, options, recent):
        self.context.prepare(item, options)
        if self.delayed:
            self.delayed.predict(item, options)
        self.recent = recent
        self.decision = str(item['id'])
        self.bids = {}

    def adjust(self, scores, scope, resources):
        if not self.adaptive:
            return
        if scope not in self.banks:
            self.data['banks'][scope] = {}
            self.banks[scope] = FormulaBank(self.data['banks'][scope])
        self.bank = bank = self.banks[scope]
        bank.evolve(resources)
        self.original = {action:entry['score'] for action,entry in scores.items()}
        for action,entry in scores.items():
            clues = self.context.issued[action]
            certainty,_,expected,n,fast,slow = clues[0] if clues else (0.,None,None,0,.5,.5)
            seen = 0
            if clues:
                row = self.db.execute('SELECT encounters FROM play_effects WHERE effect=?',
                                      (json.dumps(expected),)).fetchone()
                seen = row[0] if row else n
            features = dict(entry, novelty=1/math.sqrt(1+seen), uncertainty=1-certainty,
                            learning=slow-fast, recent_use=self.recent.get(action,0))
            entry['score'], self.bids[action] = bank.predict(features)
        leader = max(scores,key=lambda a:scores[a]['score'])
        self.changed = self.original[leader] < max(self.original.values())
        raw = {a:bank.without_compositions(v,self.bids[a]) for a,v in self.original.items()}
        self.composed_change = raw[leader] < max(raw.values())

        if self.delayed:
            previous = {a:entry['score'] for a,entry in scores.items()}
            for a,entry in scores.items():
                entry['score'] += self.delayed.votes[a]
            current = max(scores,key=lambda a:scores[a]['score'])
            self.delayed_change = previous[current] < max(previous.values())

    def feedback(self, action, effect, baseline, reward, task, success, discount, event=None):
        forecast = self.context.learn(action,effect,baseline)
        if self.adaptive:
            bank = self.bank
            counts = bank.count
            counts['reranked'] = counts.get('reranked',0) + int(self.changed)
            bank.pending[self.decision] = [self.bids[action],reward]
            if not task or success is not None:
                # Keep pre-action forecasts across checkpoints. Use actual
                # rewards only, with the existing episode return discount.
                value = 0.
                targets = []
                for receipt,local in reversed(bank.pending.values()):
                    value = local+discount*value
                    targets.append((receipt,value))
                for receipt,value in reversed(targets):
                    bank.settle(receipt,value)
                bank.pending.clear()
            forecast['comparison']['reranked'] = self.changed
            forecast['comparison']['composition_changed_leader'] = self.composed_change
        if self.delayed:
            forecast['comparison'].update(self.delayed.record(action,event))
            forecast['comparison']['delayed_reranked'] = self.delayed_change
        return forecast

    def summary(self):
        result = {}
        for scope,bank in self.banks.items():
            ranked = sorted((u for u in bank.units.values() if weight(u)>0),key=weight,reverse=True)
            result[scope] = dict(bank.count, retained=len(bank.units)-len(SIGNALS),
                voting=len(ranked), voting_formulas=sum(complexity(u['tree'])>0 for u in ranked),
                pending=len(bank.pending),
                leaders=[dict(expression=describe(u['tree']), weight=round(weight(u),6),
                              slope=round(slope(u),6)) for u in ranked[:4]])
            trees = [u for u in ranked if complexity(u['tree'])]
            if trees:
                best = trees[0]
                result[scope]['leading_formula'] = dict(expression=describe(best['tree']),
                    weight=round(weight(best),6), slope=round(slope(best),6))
        return dict(contexts=len(self.context.models), scopes=result,
                    delayed=self.delayed.summary() if self.delayed else None)


class Consequences:
    """Predict a later net outcome for each available action from visible cues.

    The world can leave a transaction open and settle it much later. Different
    transactions may interleave. Neither the duration nor the outcome is
    supplied to the predictor until it happens.
    """
    def __init__(self, data):
        self.stats = data.setdefault('stats', {})
        self.open = data.setdefault('open', {})
        self.count = data.setdefault('count', {})

    def predict(self, item, options):
        symbols = item.get('symbols') or []
        # Never let a quadratic number of derived comparisons displace
        # observations. Rotate the remaining slots across transactions so
        # field names alone cannot permanently exclude a relationship.
        direct = list(dict.fromkeys(symbols))
        derived = [r.name for r in relations(symbols) if r.name not in direct]
        offset = self.count.get('settled', 0) % max(1, len(derived))
        cues = (direct + derived[offset:] + derived[:offset])[:64]
        self.issued = {}
        self.votes = {}
        for action in options:
            receipts = {}
            total = mass = 0.
            for cue in cues:
                name = key([action,cue])
                value, n, gain = self.stats.get(name,(0.,0.,0.))
                estimate = value/(1+n)
                receipts[name] = estimate
                # An uncertain cue has no say until it beats a neutral forecast.
                w = max(0.,gain)/(1+n)
                total += w*estimate
                mass += w
            self.votes[action] = total/(1+mass)
            self.issued[action] = receipts

    def record(self, action, event):
        if event is None:
            return {}
        site, result = event['site'], event['value']
        # Each cue/action gets one independent observation per closed
        # transaction. Repeating a control cannot manufacture more trials.
        receipts = self.open.setdefault(site,{})
        for cue, guess in self.issued[action].items():
            # The final observation is scored immediately. A long history
            # must not prevent it from being evaluated.
            if result is not None or len(receipts)<512:
                receipts.setdefault(cue,guess)
        if result is None:
            return {}
        if not -1 <= result <= 1:
            raise ValueError('Outcome outside normalized range')
        del self.open[site]
        for cue,guess in receipts.items():
            y,n,gain = self.stats.get(cue,(0.,0.,0.))
            benefit = result**2 - (result-guess)**2
            updated = [.98*y+result,.98*n+1,.98*gain+benefit]
            # Once cumulative forecasts lose to abstaining, let the current
            # observation start a fresh hypothesis. It still needs to win a
            # future prediction before it can influence a decision.
            if updated[2] < 0:
                updated = [result,1.,0.]
                self.count['restarts'] = self.count.get('restarts',0)+1
            put(self.stats,cue,updated,8192)
        self.count['settled'] = self.count.get('settled',0)+1
        self.count['scored'] = self.count.get('scored',0)+len(receipts)
        return dict(delayed_credits=len(receipts))

    def summary(self):
        return dict(self.count, open=len(self.open), cues=len(self.stats),
                    voting=sum(1 for _,_,gain in self.stats.values() if gain>0))
