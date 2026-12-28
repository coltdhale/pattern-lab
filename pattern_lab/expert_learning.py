"""Small online regressions for conditional forecasts and routing.

A skill learns an effect given an action. The observer separately learns how
much of that effect KEV should borrow in the current environment. Neither
component gets to define success or execute a control.
"""
import math


def bounded(x):
    return min(1., max(-1., x))


def gate():
    return dict(cross=0., energy=0.)


def fraction(regression):
    # Regularized least squares on the difference between two forecasts.
    return max(0., min(1., regression['cross'] / (1. + regression['energy'])))


def adjust(regression, base, alternative, actual, retention):
    difference = alternative - base
    regression['cross'] = retention * regression['cross'] + difference * (actual - base)
    regression['energy'] = retention * regression['energy'] + difference * difference


def new_model(seed=None):
    return dict(mean=seed, fast=seed, count=0, speed=gate(), change=0., origin=seed)


def predict(model, fallback):
    if model['mean'] is None:
        return fallback
    slow, fast = model['mean'], model['fast']
    return bounded(slow + fraction(model['speed']) * (fast - slow))


def update(model, receipt, actual):
    # Use both estimates as they were when the action was selected. A late
    # outcome may arrive after other, more recent actions have been rated.
    adjust(model['speed'], receipt['slow'], receipt['fast'], actual, .97)
    old = model['mean']
    model['count'] += 1
    if old is None:
        model['mean'] = model['fast'] = actual
    else:
        n = model['count'] + int(model['origin'] is not None)
        model['mean'] += (actual - old) / n
        model['fast'] += (actual - model['fast']) / math.sqrt(min(n, 16))
    model['change'] = abs(predict(model, actual) - receipt['forecast'])


def new_evidence():
    return dict(blend=gate(), trials=0, gain=0., recent=0., marginal=0.,
                relative=0., influence=0., peak=0., failures=0, teaching=0., comparisons={})


def offer(ident, signature, model, evidence, baseline, controls):
    prediction = predict(model, baseline)
    weight = fraction(evidence['blend'])
    proposal = bounded(baseline + weight * (prediction - baseline))
    # Recent losses can silence a once useful expert on its next encounter.
    # Include its strongest available simpler explanation in the comparison.
    confidence = min(evidence['gain'], evidence['relative'], evidence['recent'] * 4)
    confidence += max(0.,evidence['marginal']) if confidence > 0 else 0.
    confidence = max(0., confidence) if evidence['trials'] >= 2 else 0.
    return dict(id=ident, key=signature, slow=model['mean'] if model['mean'] is not None else baseline,
                fast=model['fast'] if model['fast'] is not None else baseline,
                forecast=prediction, proposal=proposal, controls=controls,
                weight=weight, confidence=confidence, trials=evidence['trials'])


def combine(base, invitations):
    # Leave-one-out predictions measure redundancy in the deployed ensemble.
    mass = 1. + sum(r['confidence'] for r in invitations)
    value = base + sum(r['confidence'] * r['proposal'] for r in invitations)
    for r in invitations:
        r['without'] = bounded((value - r['confidence'] * r['proposal']) /
                               (mass - r['confidence']))
        r['share'] = r['weight'] * r['confidence'] / mass
    return bounded(value / mass)


def score(evidence, receipt, base, ensemble, actual):
    base_loss = (actual - base)**2
    proposal_loss = (actual - receipt['proposal'])**2
    benefit = base_loss - proposal_loss
    marginal = (actual - receipt['without'])**2 - (actual - ensemble)**2
    adjust(evidence['blend'], base, receipt['forecast'], actual, .98)
    evidence['trials'] += 1
    evidence['gain'] = .98 * evidence['gain'] + benefit
    evidence['recent'] = .65 * evidence['recent'] + benefit
    # Compare cumulative performance with each simpler explanation on its
    # own opportunities. Picking the winner *after* every answer would give
    # the cheaper alternative access to information no learner possessed.
    comparisons = evidence.setdefault('comparisons', {})
    for name, prediction in receipt['controls'].items():
        comparisons[name] = .98*comparisons.get(name, 0.) + (actual-prediction)**2 - proposal_loss
    evidence['relative'] = min([evidence['gain'], *comparisons.values()])
    evidence['teaching'] = (.98 * evidence.get('teaching', 0.) +
                            actual**2 - (actual-receipt['forecast'])**2)
    if receipt['share']:
        evidence['influence'] += 1
        evidence['marginal'] = .98 * evidence['marginal'] + marginal
    evidence['failures'] += int(benefit < 0)
    evidence['peak'] = max(evidence['peak'], evidence['gain'])
    return benefit, marginal


def priority(evidence, cost):
    useful = min(evidence['gain'], evidence['relative'], 4 * evidence['recent'])
    return max(0., useful + min(0., evidence['marginal'])) / math.sqrt(1 + cost)


def observer():
    return dict(samples=0, fast=0., slow=0., gain=0., work=0., new=0.,
                mistakes=0., changed=0., load=0., base_loss=0., mixture_loss=0.)


def regulate(state, actual, receipt, changes):
    loss = (actual - receipt['base'])**2
    mixed = (actual - receipt['value'])**2
    cost = len(receipt['offers'])
    state['samples'] += 1
    state['fast'] += .25 * (loss - state['fast'])
    state['slow'] += (loss - state['slow']) / min(100, state['samples'])
    state['gain'] = .97 * state['gain'] + loss - mixed
    state['work'] = .97 * state['work'] + cost
    state['new'] += int(any(not r['trials'] for r in receipt['offers']))
    state['mistakes'] += int(mixed > loss)
    state['changed'] = .9 * state['changed'] + .1 * changes
    state['load'] += cost
    state['base_loss'] += loss
    state['mixture_loss'] += mixed


def allocation(state, slots):
    """Adapt recall and discovery work using measured benefit and surprise."""
    shift = max(0., state['fast'] - state['slow'])
    uncertainty = 1 / math.sqrt(1 + state['samples'])
    demand = shift + uncertainty + state['changed']
    return_on_work = max(0., state['gain']) / (1 + state['work'])
    capacity = max(2, math.isqrt(slots))
    width = 2 + int((capacity - 2) * min(1., demand + math.sqrt(return_on_work)))
    return dict(width=width, explore=1 + int((width - 1) * demand / (1 + demand)),
                surprise=shift, benefit_per_call=return_on_work)
