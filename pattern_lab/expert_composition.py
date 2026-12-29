"""Learn residuals from numeric parent outputs on subsequent observations."""
import math
from itertools import combinations

from .expert_learning import bounded


def output(receipt, decision, delay=0):
    """A previous prediction has a source and reliability even after feedback."""
    return dict(id=receipt['id'], decision=decision, delay=delay,
                value=receipt['forecast'], uncertainty=1/math.sqrt(1+receipt.get('mass',receipt['trials'])))


def propose(receipt, evidence, parents):
    """Issue shallow and compound forecasts together before the choice.

    Each coefficient predicts a residual relative to the shallow model.
    Centering the operands prevents a constant parent learning the intercept.
    Products also allow combinations whose individual effects are weak.
    """
    if not parents:
        return
    shallow = receipt['forecast']
    predictions = []
    learned = evidence.get('composition', {})
    for size in (1, 2):
        for group in combinations(parents, size):
            key = ','.join(str(p['id']) for p in group)
            x = math.prod(p['value'] * (1-p['uncertainty']) for p in group)
            n, sx, sy, xx, xy, gain, recent = learned.get(key, [0.]*7)
            mean = sx / n if n else 0.
            slope = (xy - mean*sy)/(1 + max(0., xx - mean*sx))
            prediction = bounded(shallow + slope*(x-mean))
            merit = max(0., min(gain, recent*4)-math.log1p(n)*.1)
            predictions.append(dict(key=key, x=x, forecast=prediction, merit=merit))
    # A pair must improve over predictions from either input by itself.
    single = {p['key']: p['merit'] for p in predictions if ',' not in p['key']}
    for p in predictions:
        if ',' in p['key']:
            p['merit'] = max(0., p['merit'] - max(single[k] for k in p['key'].split(',')))
    winner = max(predictions, key=lambda p: p['merit'])
    share = winner['merit']/(1+winner['merit'])
    receipt['composition'] = dict(shallow=shallow, inputs=parents, alternatives=predictions,
                                  used=winner['key'] if share else None, share=share)
    receipt['forecast'] = shallow + share*(winner['forecast']-shallow)


def learn(evidence, receipt, actual, mass=1.):
    record = receipt.get('composition')
    if not record:
        return
    weights = evidence.setdefault('composition', {})
    residual = actual-record['shallow']
    for choice in record['alternatives']:
        key, x = choice['key'], choice['x']
        n, sx, sy, xx, xy, gain, recent = weights.get(key, [0.]*7)
        advantage = residual**2 - (actual-choice['forecast'])**2
        decay = .98**mass
        weights[key] = [decay*n+mass, decay*sx+mass*x, decay*sy+mass*residual,
                        decay*xx+mass*x*x, decay*xy+mass*x*residual,
                        decay*gain+mass*advantage, .8**mass*recent+mass*advantage]
    # Preserve the latest contribution and omission comparison for inspection.
    evidence['last_composition'] = dict(record, decision=receipt['issued_at'],
                                         actual=actual, prediction=receipt['local'],
                                         gain=residual**2 - (actual-receipt['local'])**2)
