"""Synthetic task definitions, kept separate from search and learning."""
from collections import Counter
from math import log
from random import Random
from time import monotonic
import json
from worlds import Dynamics,adapt,estimate,plan,resources,apply,synthesize
from objective import WEIGHTS,TERMS

def mock():
    # Prior .5, deficit equals resource use, same raw cost for both terms.
    for action,p,size,q,assoc,cost,loss,info,novel in [
        ('recall',.8,12,.55,.04,.05,.4,.1,.05),('learn',.95,14,.70,.01,.25,.2,.65,.4),
        ('imagine',.85,13,.60,.03,.20,.1,.40,.8),('rest',.55,12,.50,.05,.01,.65,0.,0.)]:
        kl=q*log(2*q)+(1-q)*log(2-2*q)
        score=-log(p)+.02*size+.2*kl+.5*assoc+.5*cost**2+loss-.4*info-.15*novel+.5*cost
        yield dict(task='mock',action=action,score=score)

def grid(seed):
    rng=Random(seed)
    vectors=[(0,1),(1,0),(-1,0),(0,-1)]
    rng.shuffle(vectors)
    def step(x,a):
        return tuple(i+j for i,j in zip(x,vectors[a]))
    model=Dynamics([(x,a,step(x,a)) for a in range(4) for x in [(2,3),(1,2),(4,3)]])
    start,target=(0,0),(6,6)
    allowed={(i,j) for i in range(7) for j in range(7) if rng.random()>.24}|{start,target}
    for method in ('bfs','reactive','ucee'):
        route,spent=plan(model,start,target,allowed,method)
        if method=='bfs' and not route:
            return
        now=start
        for a in route:
            now=step(now,a)
            assert now in allowed
        yield dict(task='grid',method=method,seed=seed,route=route,spent=spent,n=1,correct=int(now==target))

def arithmetic():
    def step(x,a):
        return (x+1,x*2,x-3)[a]
    model=Dynamics([((x,),a,(step(x,a),)) for x in (4,8,11) for a in range(3)])
    for method in ('bfs','reactive','ucee'):
        route,cost=plan(model,(2,),(15,),{(x,) for x in range(32)},method)
        trace=[2]
        for a in route:
            trace.append(step(trace[-1],a))
        yield dict(task='arithmetic',method=method,seed=0,trace=trace,spent=cost,n=1,correct=int(trace[-1]==15))

def causal(seed):
    rng=Random(11000+seed)
    for kind in ('common-cause','xor'):
        rows=[]
        for assigned in (False,True):
            for i in range(500):
                c=int(rng.random()<(.5 if kind=='common-cause' else .2))
                x=rng.randrange(2) if assigned else c^int(rng.random()<.1)
                y=c if kind=='common-cause' else x^c
                rows.append((assigned,x,y))
        truth=0. if kind=='common-cause' else .6
        for assigned in (False,True):
            effect=estimate(rows,assigned)
            yield dict(task=kind,method='randomized' if assigned else 'observational',seed=seed,
                       effect=effect,truth=truth,error=abs(effect-truth),n=1,correct=int(abs(effect-truth)<.1))

def rates(seed):
    rng=Random(12000+seed)
    for task,period,noise in [('slow',200,.25),('fast',10,.02),('heldout',31,.12)]:
        stream=[(i//period)%2 ^ int(rng.random()<noise) for i in range(600)]
        for rate in (.02,.12,.5,None):
            predictions=list(adapt(stream,rate))
            # First 200 are calibration. Continue online feedback during scoring.
            error=sum((p-y)**2 for (p,_),y in zip(predictions[200:],stream[200:]))
            hits=sum(int((p>=.5)==y) for (p,_),y in zip(predictions[200:],stream[200:]))
            yield dict(task=task,seed=seed,method=str(rate or 'adaptive'),n=400,brier=error/400,
                       correct=hits,selected=dict(Counter(a for p,a in predictions[200:])))

def tradeoffs():
    for budget in (0,12,13,32,33,60,83,100):
        for goal in (0.,.01,.1,.5,1.):
            for name in ('all','resource','idle','cost'):
                w=tuple(0. if k==name else x for k,x in zip(TERMS,WEIGHTS))
                d=resources(budget,goal,w)
                yield dict(task='budget',budget=budget,goal=goal,removed=name if name!='all' else 'none',
                           action=d.name,spent=d.spent,ledger=d.ledger)

def encode(symbols,rule):
    return [(x,apply(x,rule)) for x in symbols]

def structures(seed):
    rng=Random(seed+91000)
    # Two disjoint source vocabularies, same interface, independently fitted programs.
    cache={}
    for vocab,rule in [('abcdefghijkl',((0,1),(1,-1))),('αβγδεζηθικλμ',((0,-1),(0,1)))]:
        rows=encode([tuple(rng.sample(vocab,n)) for n in (3,4,5,6)],rule)
        program,_=synthesize(rows[:3],96)
        x,y=rows[-1]
        if program and apply(x,program)==y:
            cache[program]=.5-len(program)/256
    for task in ('exchange','composition','distractor','non-permutation'):
        rule=rng.choice([((0,1),),((0,-1),),((1,-2),)])
        if task in ('composition','distractor'):
            rule=((0,1),(1,-1))+rule
        rows=encode([tuple(rng.sample(range(100),n)) for n in (3,4,5,4,5)],rule)
        test=encode([tuple(rng.sample(range(100,200),n)) for n in (6,7,9)],rule)
        if task=='non-permutation':
            rows=[(x,x[:-1]+x[:1]) for x,_ in rows]
            test=[(x,x[:-1]+x[:1]) for x,_ in test]
        if task=='distractor':
            rows[0]=(rows[0][0],tuple(reversed(rows[0][1])))
        for method in ('memorize','mdl','ucee','library'):
            if method=='memorize':
                program,spent=None,len(rows)
            else:
                program,spent=synthesize(rows,24,cache if method=='library' else {},method)
            correct=sum((apply(x,program) if program else dict(rows).get(x))==y for x,y in test)
            yield dict(task=task,method=method,seed=seed,n=3,correct=correct,spent=spent,
                       learned=program,abstain=program is None,cached=len(cache))

def run():
    yield from mock()
    yield from arithmetic()
    yield from tradeoffs()
    for i in range(120):
        yield from grid(i)
        yield from causal(i)
        yield from structures(i)
        if i<20:
            yield from rates(i)

if __name__=='__main__':
    t=monotonic()
    with open('results/worlds.jsonl','w') as out:
        for row in run():
            print(json.dumps(row),file=out)
    print('seconds',monotonic()-t)
