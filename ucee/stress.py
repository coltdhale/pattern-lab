"""Saved randomized property tests. Loss and availability are synthetic inputs."""
from dataclasses import replace
from random import Random
from collections import Counter
from objective import *
from time import monotonic
import json,sys,os

def check(seed,n,revision,recurrent):
    extended=revision==7
    rng=Random(seed)
    outcomes=Random(seed+111000)
    stats=Counter()
    frame=Frame(100,100,frozenset(('a','b')))
    last='rest'
    for tick in range(n):
        budget=frame.budget if recurrent else rng.randrange(101)
        frame=replace(frame,budget=budget,goal=rng.choice((0.,.1,.5,1.)),
                      prior=rng.random(),paused=rng.random()<.03,
                      explore=rng.random()<.2, shutdown=tick==n-1)
        search=min(budget,rng.randrange(1,4)) if not (frame.paused or frame.shutdown) else 0
        choices=[Offer(name,rng.randint(1,30),rng.random(),rng.randrange(500),
                       rng.random(),rng.random(),rng.random(),rng.random(),
                       rng.random(),rng.random(),rng.randrange(1,40)) for name in ('a','b')]
        choices.append(Offer('forbidden',1,error=0.,loss=0.,info=1.,reuse=1.))
        d=decide(frame,choices,search,revision=revision)
        assert d.name in {'rest','halt','a','b'} and 0<=d.remaining<=budget
        assert d.spent == search+next((c.work for c in choices if c.name==d.name),0)
        assert (not frame.paused or d.name in ('rest','halt')) and d.stopped==frame.shutdown
        assert all(isfinite(row[0]) and all(unit(x) for x in row[3]) for row in d.ledger)
        stats['steps']+=1
        stats[d.name]+=1
        stats['spent']+=d.spent
        stats['resumes']+=int(tick>0 and last=='rest' and d.name in ('a','b'))
        stats['switches']+=int(last in ('a','b') and d.name in ('a','b') and last!=d.name)
        if extended and d.name in ('a','b') and frame.goal:
            stats['goal_attempts']+=1
            loss=next(c.loss for c in choices if c.name==d.name)
            # Separate outcome draw leaves the environment's seed stream alone.
            stats['completions']+=int(outcomes.random()>=loss)
        last=d.name
        frame=advance(frame,d,30 if tick%3==0 else 0)
    assert decide(frame,[],0).stopped
    return stats

if __name__=='__main__':
    assert __debug__
    extended='--v7' in sys.argv
    with open('results/stress7.jsonl' if extended else 'results/stress.jsonl','w') as out:
        for revision in ((7,) if extended else (5,6)):
            for seed in range(5):
                for recurrent,n in ((False,20000),(True,200000)):
                    t=monotonic()
                    result=check(seed,n,revision,recurrent)
                    print(json.dumps(dict(seed=seed,revision=revision,recurrent=recurrent,
                          seconds=monotonic()-t,image=os.getenv('UCEE_IMAGE'),**result)),file=out,flush=True)
