"""Frozen one-step choices for formula search. Targets stay outside the feature ledger."""
from dataclasses import dataclass
from random import Random
from objective import Frame,Offer,decide
from formula import Formula
from programs import generate,inputs,label,differences
from similarity import match,structural
from transfer import crossfit
from sequence import Predictor

# One measured outcome per case. Multiple related requirements do not get extra votes.
FAMILIES={'forecast':'U12-02','program':'U06-20','resources':'U16-07','rates':'U34-01'}
SPLITS=('train','validation','test')
SIZE=64

@dataclass(frozen=True)
class Case:
    family:str
    index:int
    frame:Frame
    offers:tuple
    cost:int
    rewards:dict

    def ledger(self):
        d=decide(self.frame,self.offers,self.cost,revision=7,formula=Formula())
        assert d.ledger
        return d.ledger

def case(family,index,offers,cost,budget,rewards,**kwargs):
    return Case(family,index,Frame(budget,budget,frozenset(o.name for o in offers),**kwargs),
                tuple(offers),cost,rewards)

def forecast(index,rng,split):
    motif=[rng.randrange(2) for _ in range(rng.randrange(2,8+split))]
    repetitions=rng.randrange(25,90)
    noise=rng.choice((0.,.08,.16))
    data=[motif[i%len(motif)]^int(rng.random()<noise) for i in range(repetitions+1)]
    m=Predictor()
    for y in data[:-1]:
        m.issue(18)
        m.observe(y)
    m.issue(18)
    offers=[]
    rewards={'rest':.75}
    for key,(p,n,row) in m.bank.items():
        k,decay=key
        err=m.loss[key]
        offers.append(Offer(str(key),k+1,err,2*k,p,(p-m.bank[0,decay][0])**2,
                            .5*err+.5*min(p,1-p),samples=m.total))
        rewards[str(key)]=1-(data[-1]-p)**2
    return case('forecast',index,offers,18,24,rewards)

def program(index,rng,mask,bank,library,cost):
    order=rng.sample(range(8),8)
    n=rng.choice((4,5,6))
    seen,test=order[:n],order[n:]
    visible=label(mask,seen)
    sim=match(library,visible,seen)
    grad=structural(library,visible,seen)
    offers=[]
    rewards={'rest':0.}
    for k,e in bank.items():
        deps=[p for p in (k,*e.parents) if p in library]
        fit=differences(k,visible,seen[:-2])/(n-2)
        err=differences(k,visible,seen[-2:])/2
        loss=differences(k,visible,seen)/n
        offers.append(Offer(str(k),e.nodes,err,4*e.nodes,1-loss,fit,loss,
                      reuse=max((library[p] for p in deps),default=0.),samples=n,
                      cosine=max([0.]+[sim[p] for p in deps]),
                      edge_cosine=max([0.]+[grad[p] for p in deps])))
        rewards[str(k)]=1-differences(k,mask,test)/len(test)
    return case('program',index,offers,cost,cost+128,rewards)

def resources(index,rng):
    budget=rng.randrange(15,101)
    goal=rng.choice((.01,.1,.3,.7,1.))
    offers=[]
    utilities={'rest':0.}
    for i in range(4):
        cost=rng.randint(4,80)
        actual=min(.99,.4+.007*cost+rng.uniform(-.15,.15))
        n=rng.randint(4,30)
        predicted=(.5+sum(rng.random()<actual for _ in range(n)))/(n+1)
        offers.append(Offer(str(i),cost,loss=1-predicted,samples=n))
        if cost+4<=budget:
            utilities[str(i)]=goal*actual-.25*cost/budget
    # Regret relative to the best feasible strategy under a declared external price.
    best=max(utilities.values())
    rewards={k:1-(best-v)/1.25 for k,v in utilities.items()}
    return case('resources',index,offers,4,budget,rewards,goal=goal)

def rates(index,rng,split):
    period=rng.randint(6,45+split*5)
    noise=rng.uniform(.01,.35)
    last=rng.randrange(35,160)
    bits=[(i//period)%2 ^ int(rng.random()<noise) for i in range(last+1)]
    offers=[]
    rewards={'rest':.75}
    for a in (.01,.05,.15,.4,.8):
        p=.5
        error=.25
        for y in bits[:-1]:
            error=.9*error+.1*(p-y)**2
            p+=a*(y-p)
        offers.append(Offer(str(a),1,error,belief=p,loss=error,samples=last))
        rewards[str(a)]=1-(bits[-1]-p)**2
    return case('rates',index,offers,5,6,rewards)

def targets(split):
    x,y,z=[e.table for e in inputs()]
    masks=sorted(set(range(256))-{x^y,y^z})
    Random(6500).shuffle(masks)
    start=SPLITS.index(split)*SIZE
    return masks[start:start+SIZE]

def cases(split,seed):
    part=SPLITS.index(split)
    x,y,z=[e.table for e in inputs()]
    lib=crossfit([x^y,y^z])[0].freeze()
    bank,cost=generate(92,lib)
    for i,mask in enumerate(targets(split)):
        rng=Random(1000000*seed+1000*part+i)
        yield forecast(i,rng,part)
        yield program(i,rng,mask,bank,lib,cost+4)
        yield resources(i,rng)
        yield rates(i,rng,part)
