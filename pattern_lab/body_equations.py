"""Tiny, closed regression language for online, action-conditioned forecasts.

A rule is a line in one generated feature, y = bias + slope * f(x). No
text parsing or generated executable code. The search population is updated
only after scoring the forecasts frozen for a confirmed physical transition.
"""
import math

FEATURES = ('charge', 'ground', 'contact', 'front', 'light', 'stride', 'turn',
            'load', 'strain', 'hunger', 'thirst', 'temperature', 'touch')
TARGETS = ('charge', 'stride', 'turn', 'contact', 'ground', 'load', 'touch',
           'hunger', 'thirst', 'temperature', 'strain')
WIDTHS = (8, 32, 96)
# Six challengers + one protected incumbent per output and motor.
SLOTS = 7
MIN_TRIALS = 8


def clip(x, bound=1.):
    return max(-bound, min(bound, x))


def features(s):
    return [s[3], s[4], s[5], s[6], s[2], 2*s[8]-1, 2*s[9]-1,
            s[39], s[40], s[41], s[42], s[43], s[44]]


def response(before, after):
    # Deltas for accumulating stocks, absolute values for transients.
    return [clip((after[3]-before[3])*32), clip((2*after[8]-1)*5),
            clip((2*after[9]-1)*5), after[5], after[4], after[39]-before[39],
            after[44], *[clip((after[i]-before[i])*32) for i in (41,42,43,40)]]


def term(spec, x):
    op, i, j = spec
    if op == 'linear':
        return x[i]
    if op == 'product':
        return x[i]*x[j]
    if op == 'distance':
        return abs(x[i]-x[j])
    if op == 'ratio':
        return x[i]/(1+abs(x[j]))
    raise ValueError('Unknown feature operation')


def describe(rule):
    op, i, j = rule['spec']
    a, b = FEATURES[i], FEATURES[j]
    expr = {'linear': a, 'product': f'({a} * {b})', 'distance': f'abs({a} - {b})',
            'ratio': f'({a} / (1 + abs({b})))'}[op]
    return f"{rule['bias']:.5f} {rule['slope']:+.5f} * {expr}"


def fit(rows, index, spec, width):
    values = [(term(spec, x), y[index]) for x,y in rows[-width:]]
    n = len(values)
    xbar = sum(x for x,y in values)/n
    ybar = sum(y for x,y in values)/n
    var = sum((x-xbar)**2 for x,y in values)
    if var < .001:
        return None
    slope = clip(sum((x-xbar)*(y-ybar) for x,y in values)/(var+.01), 4.)
    return dict(spec=spec, width=width, slope=slope, bias=ybar-slope*xbar,
                trials=0, gain=0., recent=0., errors=0.)


def merit(rule):
    # Use both recent and long-term improvement. A tiny complexity cost
    # breaks ties in favor of simpler approximations.
    cost = .00002 if rule['spec'][0]=='linear' else .00005
    return min(rule['gain']/(rule['trials']+4), rule['recent'])-cost


def best(rules):
    return max((r for r in rules if r['trials'] >= MIN_TRIALS and merit(r)>0),
               key=merit, default=None)


def evaluate(rule, x):
    return clip(rule['bias']+rule['slope']*term(rule['spec'], x))


def propose(model, x):
    base = model['mean']
    y = list(base)
    for i, candidates in enumerate(model['rules']):
        winner = best(candidates)
        if winner:
            y[i] = evaluate(winner, x)
    return y


def model():
    return dict(n=0, mean=[0.]*len(TARGETS), rows=[], rules=[[] for _ in TARGETS],
                loss=0., streak=0, shifts=0, generated=0, comparisons=0, gain=0.)


def advance(m, x, y):
    """Each candidate sees the result only after making its prediction."""
    predictions = propose(m, x)
    base = m['mean']
    for i, rules in enumerate(m['rules']):
        control = (base[i]-y[i])**2
        served = best(rules) is not None
        for rule in rules:
            loss = (evaluate(rule, x)-y[i])**2
            gain = control-loss
            rule['trials'] += 1
            rule['errors'] += loss
            rule['gain'] += gain
            rule['recent'] = .85*rule['recent']+.15*gain
        if served:
            m['comparisons'] += 1
            m['gain'] += control-(predictions[i]-y[i])**2
    # Sustained motor prediction failures can indicate new wiring. Don't
    # discard a model merely because of a collision or one surprising frame.
    loss = sum((predictions[i]-y[i])**2 for i in (1,2))/2
    m['streak'] = m['streak']+1 if (m['n']>=8 and loss>m['loss']+.10 and not y[3]) else 0
    if m['streak'] >= 3:
        m['shifts'] += 1
        m.update(n=0, rows=[], rules=[[] for _ in TARGETS], streak=0, loss=0.)
    m['loss'] += .08*(loss-m['loss'])
    m['n'] += 1
    for i,value in enumerate(y):
        base[i] += max(.12, 1/m['n'])*(value-base[i])
    m['rows'].append([x,y])
    del m['rows'][:-max(WIDTHS)]
    if m['n'] < 8:
        return
    # At most two new fixed equations per real observation. Enumerate the
    # first-order terms before composing them. Never refit a scored formula.
    for k in range(2):
        t = (m['n']-8)*2+k
        target = t % len(TARGETS)
        turn = t//len(TARGETS)
        a = (turn+target) % len(FEATURES)
        b = (a+turn//len(FEATURES)) % len(FEATURES)
        op = ('linear','product','distance','ratio')[(turn//len(FEATURES))%4]
        rule = fit(m['rows'], target, [op,a,b], WIDTHS[turn%len(WIDTHS)])
        if rule is None:
            continue
        bank = m['rules'][target]
        if len(bank) >= SLOTS:
            incumbent = best(bank)
            old = [r for r in bank if r is not incumbent and r['trials'] >= MIN_TRIALS]
            if not old:
                continue
            bank.remove(min(old, key=merit))
        bank.append(rule)
        m['generated'] += 1
