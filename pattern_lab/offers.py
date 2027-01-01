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


def estimate(model, inputs):
    logit = math.sumprod(model['weights'],inputs) if hasattr(math,'sumprod') else math.fsum(
        w*x for w,x in zip(model['weights'],inputs,strict=True))
    return math.tanh(.5*(logit+sum(correction(t,inputs) for t in model.get('trees',()))))


def learn(model, inputs, reward):
    """Online logistic regression with a per-parameter AdaGrad step."""
    residual = .5*(reward-estimate(model, inputs))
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
            return 'preserved'
        self.install(model)
        return 'installed'

    def observe(self, trace, reward):
        if trace['mode'] in MODES and self.mode == trace['mode']:
            model = self.read()
            learn(model, trace['inputs'], reward)
            self.install(model)

    def choose(self, offers, plan, rng):
        self.calls += 1
        model = self.read() if self.mode in MODES else None
        for action,(work,vector) in offers.items():
            if model:
                others = [v for a,(_,v) in offers.items() if a!=action]
                inputs = features(self.mode, vector, others)
                prediction = estimate(model,inputs)
            else:
                prediction, inputs = 1-2*vector[LOSS], []
            row = plan[action]
            row.update(score=prediction,utility=prediction,exploration=0.,research=0.,
                       offer=dict(mode=self.mode,inputs=inputs,work=work,estimate=prediction))
        def rank(a):
            return plan[a]['score'], -offers[a][0]
        best = max(map(rank,offers))
        return rng.choice([a for a in offers if rank(a)==best])
