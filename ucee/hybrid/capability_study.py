"""Blind chronological replay of confirmed embodied transitions.

This runner consumes a local journal offline. It never calls the resident.
The original motor and reward are fixed, so this measures predictions and
representation, not the outcomes of choices the new planner would have made.
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from nextlab.model import BINARY, nodes, value
from pattern_lab.body_planning import Investigations
from pattern_lab.capabilities import outcomes
from pattern_lab.village import physical_effect
from pattern_lab.temporal_forecasts import HORIZONS


def frames(source, first, length):
    # Need the next observation to recover the actual successor sensor vector.
    event = receipt = None
    with source.open('rb') as stream:
        for line in stream:
            if b'Village' not in line[:160] or not line.endswith(b'\n'):
                continue
            item = json.loads(line)
            if item['topic']=='Village':
                if receipt:
                    if (item['number']!=event['number']+1 or item['observation'].get('reset_context')
                            or receipt['energy']!=item['observation']['sensors'][3]):
                        raise ValueError('Missing or discontinuous transition')
                    yield event,receipt,item['observation']['sensors']
                    length -= 1
                    first += 1
                    if length == 0:
                        return
                event = item
                receipt = None
            elif item['topic']=='Village feedback' and item['forEvent']==first:
                if (not event or event['number']!=first or event['id']!=item['forDecision']
                        or item.get('revision') is None):
                    raise ValueError('Unmatched protocol 3 receipt')
                receipt = item
    raise ValueError('Incomplete requested window')


def frame(s):
    return dict(grounded=bool(s[4]), contact=bool(s[5]), flow=[2*v-1 for v in s[7:10]],
                protocol=3,organs=s[39:45])


def fit(expressions, examples):
    return min(expressions,key=lambda e:(sum((value(e,x)-y)**2 for x,y in examples),nodes(e)))


def discovery(samples, lag=1):
    """Two generations of UCEE arithmetic, frozen before the final third."""
    split = len(samples)*2//3
    # Consecutive return windows overlap. Purge all training windows
    # containing a receipt that appears in the first evaluation target.
    train,test = samples[:split-lag+1],samples[split:]
    indices = list(range(len(train[0][0])))
    trees = indices+[(op,i,j) for op in BINARY for i in indices for j in indices if i!=j]
    champion = fit(trees,train)
    trees += [(op,champion,k) for op in BINARY for k in indices]
    chosen = fit(trees,train)
    def mse(tree):
        return sum((value(tree,x)-y)**2 for x,y in test)/len(test)
    return dict(train=len(train),purged=lag-1,evaluated=len(test),expression=chosen,tried=len(trees),
                baseline=mse(0),loss=mse(chosen))


def study(records):
    learner = Investigations({})
    stats = Counter()
    states = set()
    jitter, trials = {},defaultdict(list)
    for event, receipt, after in records:
        item = event['observation']
        action = event['action']
        effect = physical_effect(frame(item['sensors']),frame(after),
                                 jitter.setdefault(action,[[],[],[]]))
        state = learner.begin(item['sensors'],item['actions'],item.get('reset_context',False))
        if state:
            states.add(state)
            stats['abstracted'] += 1
        stats['count'] += 1
        stats['reencoded'] += int(effect!=receipt['effect'])
        stats['routesAvailable'] += int(bool(learner.best))
        stats['multiStepRoutes'] += int(len(learner.best)>1)
        # Only the chosen motor has a real label. Predictions were computed
        # using earlier receipts, before confirm adds this case.
        def collect(frozen, target):
            raw = [v for name,v in frozen['values'].items() if name.startswith('x')]
            trials[frozen['role']].append((raw,target))
        if action in learner.memory:
            collect(learner.memory[action], (1+receipt['reward'])/2)
        for (a,token),forecast in learner.probes.items():
            if a==action:
                collect(forecast,float(token in outcomes(effect)))
        # Record delayed targets at maturity, never at the origin.
        for h in HORIZONS:
            if len(learner.temporal.pending)<h-1:
                continue
            trail = learner.temporal.pending[-(h-1):]
            frozen = trail[0][3].get('credit/'+str(h))
            if frozen:
                rewards = [r[2] for r in trail]+[receipt['reward']]
                w = learner.temporal.weights[:h]
                collect(frozen,(1+sum(a*b for a,b in zip(w,rewards))/sum(w))/2)
        learner.confirm(action,after,effect,receipt['reward'])
    return dict(stats=dict(stats),distinctCapabilityStates=len(states),
                questionsResolved=learner.data['resolved'],questionsExpired=learner.data['expired'],
                formulas={k:discovery(v, int(k.split('/')[1]) if k.startswith('credit/') else 1)
                          for k,v in trials.items() if len(v)>=30 and
                          (not k.startswith('credit/') or len(v)>=2*int(k.split('/')[1]))})


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('journal',type=Path)
    parser.add_argument('first', type=int)
    parser.add_argument('--count',type=int,default=600)
    args = parser.parse_args()
    print(json.dumps(study(frames(args.journal,args.first,args.count)),indent=2))
