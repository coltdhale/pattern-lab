"""Independent closed-loop simulation. One policy must live with its own choices.

An external dispatcher creates perishable orders with heterogeneous costs and deadlines.
Outcomes are revealed after a delay. Energy and unsettled jobs persist between decisions.
"""
from dataclasses import dataclass,replace
from random import Random
from statistics import mean
from objective import Frame,Offer,advance,decide
from formula import Formula

@dataclass(frozen=True)
class Job:
    name:str
    lane:int
    value:int
    cost:int
    deadline:int
    delay:int
    succeeds:bool  # held only by the evaluator

def environment(seed,ticks=36):
    rng=Random(seed)
    # Generate before any action. Policies face the same arrivals, replenishment
    # and potential outcomes regardless of the number of orders they attempt.
    fast=rng.randrange(2)
    for t in range(ticks):
        if t==ticks//2:
            fast=1-fast
        lane=rng.randrange(2)
        p=.94 if lane==fast else .36
        job=Job(str(t),lane,rng.randint(2,10),rng.randint(3,10),t+rng.randint(1,4),
                rng.randint(1,3),rng.random()<p)
        yield job,rng.randint(1,4) if t%9<5 else rng.randint(5,10)

def dispatch(formula,seed,trace=None):
    events=list(environment(seed))
    f=Frame(25,32,frozenset())
    open_jobs=[]
    pending=[]
    history=[[],[]]
    earned=spent=successes=attempts=rests=resumes=0
    was_rest=False
    for t,(incoming,refill) in enumerate(events):
        for due,job in pending:
            if due==t:
                history[job.lane].append(int(job.succeeds))
                successes+=int(job.succeeds)
                earned+=job.value*job.succeeds
        pending=[item for item in pending if item[0]>t]
        open_jobs=[j for j in open_jobs if j.deadline>=t]+[incoming]
        # Scan the oldest jobs first. Every inspected alternative costs one unit.
        inspected=open_jobs[:min(len(open_jobs),f.budget)]
        offers=[]
        for j in inspected:
            recent=history[j.lane][-5:]
            n=len(recent)
            p=(sum(recent)+1)/(n+2)
            urgency=1/(1+j.deadline-t)
            benefit=p*(j.value/10)*(.8+.2*urgency)
            offers.append(Offer(j.name,j.cost,error=1-p,belief=p,loss=1-benefit,
                                bits=4*j.delay,info=1/(n+2),novelty=1/(n+1),
                                reuse=max(0.,p-.5),samples=n))
        f=replace(f,allowed=frozenset(j.name for j in inspected))
        d=decide(f,offers,len(inspected),revision=7,formula=formula)
        job=next((j for j in inspected if j.name==d.name),None)
        if d.spent!=len(inspected)+(job.cost if job else 0) or d.remaining<0:
            raise RuntimeError('Closed-loop charge mismatch')
        if job:
            attempts+=1
            resumes+=int(was_rest)
            pending.append((t+job.delay,job))
            open_jobs.remove(job)
        else:
            rests+=1
        was_rest=not job
        spent+=d.spent
        if trace is not None:
            trace.append(dict(t=t,budget=f.budget,spent=d.spent,arrived=incoming.name,
                              selected=d.name,waiting=len(open_jobs),pending=len(pending),
                              externalRefill=refill,settledValue=earned))
        f=advance(f,d,refill)
    # Honor commitments through the terminal boundary, with no new actions.
    for due,job in pending:
        successes+=int(job.succeeds)
        earned+=job.value*job.succeeds
    return dict(seed=seed,value=earned,available=sum(j.value for j,_ in events),
                deliveries=successes,attempts=attempts,spent=spent,rests=rests,resumes=resumes)

def measure(formula,seeds):
    trials=[dispatch(formula,seed) for seed in seeds]
    return {key:round(mean(row[key] for row in trials),3) for key in trials[0] if key!='seed'}

def compare(formula,first,count):
    seeds=range(first,first+count)
    return dict(firstSeed=first,episodes=count,ticks=36,leader=measure(formula,seeds),
                baseline=measure(Formula(),seeds))

if __name__=='__main__':
    import json
    from pathlib import Path
    source=json.loads(Path('results/current.json').read_text())
    f=Formula.parse(source['leader']['formula'])
    result=compare(f,670000,128)
    print(result)
    result['id']=source['leader']['id']
    result['trials']=[]
    for seed in range(670000,670128):
        trace=[]
        result['trials'].append(dict(leader=dispatch(f,seed,trace),baseline=dispatch(Formula(),seed),trace=trace))
    Path('results/rollout.json').write_text(json.dumps(result))
