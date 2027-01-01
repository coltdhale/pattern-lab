"""Transfer value estimates across anonymous menus by binding attributes to actions.

Only the observation is available here. No UCEE grader, scenario keys, results,
or simulator methods are imported into the resident.
"""
import json
import math

# Channel order of the v7 public offer schema. Identity and budget enforcement
# stay at the interface. Action strings are local names, never predictor inputs.
FIELDS = ('prediction', 'length', 'stability', 'mismatch', 'resource', 'loss',
          'information', 'novelty', 'cost', 'idle', 'reuse', 'cosine', 'edge')


def decode(item):
    if item.get('stream') != 'offers' or not item.get('actions'):
        return None
    rows = {name:{} for name in item['actions']}
    for symbol in item.get('symbols') or ():
        try:
            action,key,raw = symbol.rsplit('/',2)
            if action not in rows:
                raise ValueError
            if key.isdecimal() and int(key)<len(FIELDS):
                key = FIELDS[int(key)]
            if key in rows[action]:
                raise ValueError
            if key=='work':
                value = int(raw)
                if not 0<=value<=10**6:
                    raise ValueError
            else:
                value = float(raw)
                if key not in FIELDS or not 0<=value<=1:
                    raise ValueError
            rows[action][key] = value
        except ValueError:
            raise ValueError('Malformed offer attribute') from None
    if any(len(r)!=1+len(FIELDS) for r in rows.values()):
        raise ValueError('Incomplete offer menu')
    return {a:(r['work'],tuple(r[f] for f in FIELDS)) for a,r in rows.items()}


MODES = ('linear', 'relative', 'calibrated')
LOSS = FIELDS.index('loss')


def features(mode, vector, others):
    """Compare with alternatives, excluding the selected observation itself."""
    values = [1., *vector]
    if mode in ('relative', 'calibrated'):
        # Keep direction as well as magnitude. A small gap can matter when
        # every other choice is almost identical. No dependence on menu order.
        for x, column in zip(vector, zip(*others) if others else zip(vector), strict=True):
            lo, hi = min(column), max(column)
            span = max(hi, x) - min(lo, x)
            values.extend((x-lo, x-hi, float(x<=lo), float(x>=hi),
                           (x-lo)/span if span else 0.))
        # Learn interactions such as the cost of gathering information
        # depending on how uncertain the existing evidence is.
        for i, x in enumerate(vector):
            values.extend(x*y for y in vector[i:])
    return values


def initial(mode):
    if mode not in MODES:
        raise ValueError('Unknown offer model')
    weights = [0.]*len(features(mode, [0.]*len(FIELDS), []))
    weights[0], weights[1+LOSS] = 2., -4.
    model = dict(schema=1, fields=list(FIELDS), mode=mode, weights=weights,
                 squares=[0.]*len(weights), observations=0)
    if mode=='calibrated':
        model['trees'] = []
    return model


def validate(model):
    if not isinstance(model,dict):
        raise ValueError('Invalid offer model')
    template = initial(model.get('mode'))
    if 'budget' in model and model['mode']=='calibrated':
        template['budget'] = None
    if (model.keys()!=template.keys() or model['schema']!=1 or model['fields']!=list(FIELDS)
            or type(model['observations']) is not int or model['observations']<0):
        raise ValueError('Invalid offer model schema')
    for key in ('weights','squares'):
        values = model[key]
        if (not isinstance(values,list) or len(values)!=len(template[key])
                or any(type(v) not in (int,float) or not -1e12<=v<=1e12 for v in values)
                or (key=='squares' and min(values)<0)):
            raise ValueError('Invalid offer parameters')
    trees = model.get('trees', [])
    if not isinstance(trees,list) or len(trees)>16:
        raise ValueError('Too many calibration trees')
    for root in trees:
        check_tree(root, len(model['weights']), 5)
    if 'budget' in template:
        budget = model['budget']
        if (not isinstance(budget,dict) or set(budget)-{'price','policy','support'}!={'version','trees','examples'}
                or type(budget.get('price',0)) not in (int,float) or not 0<=budget.get('price',0)<=32
                or budget['version']!=1 or type(budget['examples']) is not int or budget['examples']<1
                or not isinstance(budget['trees'],list) or not 1<=len(budget['trees'])<=16):
            raise ValueError('Invalid budget model')
        if 'policy' in budget:
            policy = budget['policy']
            if ('price' in budget or type(policy) is not dict or set(policy)-{'information'}!={'scale','rate','limit'}
                    or type(policy.get('information',False)) is not bool
                    or any(type(policy[k]) not in (int,float) or not 0<=policy[k]<=bound
                           for k,bound in [('scale',2),('rate',64),('limit',2)])):
                raise ValueError('Invalid budget policy')
        width = len(budget_inputs((0,[0.]*len(FIELDS)),[]))
        for root in budget['trees']:
            check_tree(root,width,5)
        if 'support' in budget:
            roots = budget['support']
            if 'policy' not in budget or type(roots) is not list or not 1<=len(roots)<=16:
                raise ValueError('Invalid support estimator')
            size = len(context_features([[0.]*len(FIELDS)]))
            for tree in roots:
                check_tree(tree,size,5)


def check_tree(node, width, depth):
    if type(node) in (int,float) and -2<=node<=2:
        return
    if (not depth or type(node) is not list or len(node)!=4 or type(node[0]) is not int
            or not 0<=node[0]<width or type(node[1]) not in (float,int) or not -1<=node[1]<=1):
        raise ValueError('Invalid calibration tree')
    for child in node[2:]:
        check_tree(child, width, depth-1)


def correction(node, inputs):
    while isinstance(node,list):
        column, threshold, lower, upper = node
        node = lower if inputs[column]<=threshold else upper
    return node


def log_odds(model, inputs):
    logit = math.sumprod(model['weights'],inputs) if hasattr(math,'sumprod') else math.fsum(
        w*x for w,x in zip(model['weights'],inputs,strict=True))
    return logit+sum(correction(t,inputs) for t in model.get('trees',()))


def budget_inputs(option, alternatives):
    """Pool two error estimates and compare available improvements with work."""
    work,v = option
    def pooled(x):
        return .5*(x[0]+x[LOSS])
    rivals = alternatives or [option]
    cost = FIELDS.index('cost')
    value = pooled(v)
    best = min(pooled(x) for _,x in rivals)
    cheaper = [pooled(x) for w,x in rivals if w<work]
    expensive = [pooled(x) for w,x in rivals if w>work]
    margin = best-value
    noise = v[FIELDS.index('mismatch')]
    return [
        *v, work/(work+1), value, margin, margin/(abs(margin)+noise+.001),
        min(cheaper,default=value)-value, min(expensive,default=value)-value,
        v[cost]-min(x[cost] for _,x in rivals),
        min(x[0] for _,x in rivals)-v[0], min(x[LOSS] for _,x in rivals)-v[LOSS],
        sum(w<work for w,_ in rivals)/len(rivals),
        sum(pooled(x)<value for _,x in rivals)/len(rivals),
    ]


def estimate(model, inputs, adjustment=0.):
    return math.tanh(.5*(log_odds(model,inputs)+adjustment))


def priced_value(prediction, cost, price):
    """Expected success discounted for the fraction of capacity spent."""
    if not price:
        return prediction
    return (1+prediction)*math.exp(-price*cost)-1


def opportunity_charge(vectors):
    """Shrink the whole menu's price when further evidence is valuable.

    Use the same factor for every control. No option gets a positive bonus
    for claiming information. Normalized work and information are compared
    on the same scale, with a smooth transition around equal magnitudes.
    """
    work = max(v[FIELDS.index('cost')] for v in vectors)
    information = max(v[FIELDS.index('information')] for v in vectors)
    return work**2/(work**2+information**2) if information else 1.


def context_features(vectors):
    """Summarize evidence without names, order, work codes or menu size."""
    out = []
    for field in ('prediction','loss','mismatch','information','novelty','reuse','cosine','edge'):
        values = [v[FIELDS.index(field)] for v in vectors]
        mean = math.fsum(values)/len(values)
        out.extend((mean,math.sqrt(math.fsum((x-mean)**2 for x in values)/len(values))))
    return out


def support_weight(trees, vectors):
    """Interpolate back to the original predictor outside the practice distribution."""
    if not trees:
        return 1.
    x = context_features(vectors)
    return .5+.5*math.tanh(.5*sum(correction(t,x) for t in trees))


def surplus(logit, adjustment, extra_cost, policy, charge=1.):
    """A bounded work penalty cannot erase arbitrarily strong evidence."""
    return (logit + policy['scale']*adjustment
            - charge*min(policy['rate']*extra_cost,policy['limit']))


def learn(model, inputs, reward, adjustment=0.):
    """Online logistic regression with a per-parameter AdaGrad step."""
    residual = .5*(reward-estimate(model, inputs,adjustment))
    weights, squares = model['weights'], model['squares']
    for i, value in enumerate(inputs):
        gradient = residual*value
        squares[i] += gradient*gradient
        weights[i] += .24*gradient/math.sqrt(.25+squares[i])
    model['observations'] += 1


class OfferLearner:
    """Keep learned weights and feedback receipts in the same SQLite transaction."""
    def __init__(self, db):
        self.db = db
        self.calls = 0
        db.execute('CREATE TABLE IF NOT EXISTS offer_model (id INTEGER PRIMARY KEY, state TEXT)')
        model = self.read()
        validate(model)
        self.mode = model['mode']

    def read(self):
        row = self.db.execute('SELECT state FROM offer_model WHERE id=1').fetchone()
        return json.loads(row[0]) if row else initial('relative')

    def install(self, model):
        validate(model)
        self.db.execute('INSERT OR REPLACE INTO offer_model VALUES (1,?)',
                        (json.dumps(model,allow_nan=False),))
        self.mode = model['mode']

    def seed_once(self, model):
        if self.db.execute('SELECT 1 FROM offer_model WHERE id=1').fetchone():
            # An additive correction is compatible only with the exact anchor
            # it was fitted on. Preserve even a single intervening update.
            if 'budget' in model and self.read()=={k:v for k,v in model.items() if k!='budget'}:
                self.install(model)
                return 'extended'
            return 'preserved'
        self.install(model)
        return 'installed'

    def observe(self, trace, reward):
        if trace['mode'] in MODES and self.mode == trace['mode']:
            model = self.read()
            learn(model, trace['inputs'], reward,trace.get('adjustment',0.))
            self.install(model)

    def choose(self, offers, plan, rng):
        self.calls += 1
        model = self.read() if self.mode in MODES else None
        price = model.get('budget',{}).get('price',0.) if model else 0.
        policy = model.get('budget',{}).get('policy') if model else None
        cost = FIELDS.index('cost')
        floor = min(x[cost] for _,x in offers.values()) if policy else 0.
        charge = (opportunity_charge([v for _,v in offers.values()])
                  if policy and policy.get('information') else 1.)
        support = (support_weight(model['budget'].get('support'),[v for _,v in offers.values()])
                   if policy else 1.)
        for action,(work,vector) in offers.items():
            adjustment = 0.
            if model:
                others = [row for a,row in offers.items() if a!=action]
                inputs = features(self.mode, vector, [v for _,v in others])
                if 'budget' in model:
                    budget = budget_inputs((work,vector),others)
                    adjustment = sum(correction(t,budget) for t in model['budget']['trees'])
                if policy:
                    base = log_odds(model,inputs)
                    adjustment *= support
                    utility = math.tanh(.5*surplus(base,adjustment,vector[cost]-floor,policy,charge*support))
                    adjustment *= policy['scale']
                    prediction = math.tanh(.5*(base+adjustment))
                else:
                    prediction = estimate(model,inputs,adjustment)
            else:
                prediction, inputs = 1-2*vector[LOSS], []
            row = plan[action]
            if not policy:
                utility = priced_value(prediction,vector[cost],price)
            row.update(score=utility,utility=utility,exploration=0.,research=0.,
                       offer=dict(mode=self.mode,inputs=inputs,work=work,estimate=prediction,
                                  adjustment=adjustment))
        def rank(a):
            return plan[a]['score'], -offers[a][0]
        best = max(map(rank,offers))
        return rng.choice([a for a in offers if rank(a)==best])
