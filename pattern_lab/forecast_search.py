"""Small UCEE expression search per prediction task, also usable offline.

Each index is a visible estimate in [0,1], never a desired motor, task label
or hidden result. Generate a bounded set without parsing or executing code.
The first feature is the baseline. A winning expression is allowed to predict
a quantity, never to select an action or supply its own training label.
"""
from itertools import combinations
from math import isfinite

OPS = {'mean': lambda a,b:(a+b)/2, 'product':lambda a,b:a*b,
       'and':min, 'or':max, 'gap':lambda a,b:abs(a-b)}
MIN_EVIDENCE = 8


def candidates(values):
    if not 2 <= len(values) <= 6 or any(not 0 <= v <= 1 for v in values):
        raise ValueError('Expected bounded forecast inputs')
    options = {f'x{i}':v for i,v in enumerate(values)}
    for i,j in combinations(range(len(values)),2):
        for name, op in OPS.items():
            options[f'{name}(x{i},x{j})'] = op(values[i],values[j])
    return options


def predict(bank, role, values):
    proposals = candidates(values)
    prior = bank.get(role,{})
    def merit(name):
        n,total,recent = prior.get(name,(0,0.,0.))
        if n < MIN_EVIDENCE:
            return 0.
        return min(total/n, recent)
    winner = max(proposals,key=merit)
    return dict(role=role, values=proposals, winner=winner, estimate=proposals[winner])


def grade(bank, frozen, actual):
    if not isfinite(actual) or not 0 <= actual <= 1:
        raise ValueError('Invalid target')
    scores = bank.setdefault(frozen['role'],{})
    base = (frozen['values']['x0']-actual)**2
    for name,prediction in frozen['values'].items():
        n,total,recent = scores.get(name,[0,0.,0.])
        gain = base-(prediction-actual)**2
        scores[name] = [n+1,total+gain,recent+.1*(gain-recent)]
