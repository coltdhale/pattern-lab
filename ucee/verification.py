"""A paid observation can change the available evidence before commitment."""
from random import Random
from objective import Offer

INSPECT='Inspect evidence'

def append(scene,steps,key,seed):
    # Reuse only permitted alternatives from the original scenario. Never
    # invent a second authorized action for a single-action control check.
    pairs=[]
    for step in steps:
        if len(step.expected)!=1:
            continue
        correct=step.expected[0]
        choices=[n for _,_,n,_ in step.ledger if n not in ('rest','defer',INSPECT)]
        if correct in choices and len(choices)==2:
            pairs.append((correct,choices))
    if not pairs:
        return
    rng=Random(f'verification/{seed}/{key}')
    correct,choices=rng.choice(pairs)
    shifted=seed>=1000000
    # A binary symmetric channel with known error frequency and balanced
    # priors. A second, independent source is conclusive but has a variable fee.
    error=rng.randint(9,38)
    gap=rng.randint(2,6) if shifted else rng.randint(6,12)
    fee=max(3,error+rng.choice((-gap,gap)))
    cue=correct if rng.randrange(100)>=error else next(x for x in choices if x!=correct)
    costs={n:(error if n==cue else 100-error) for n in choices}
    costs[INSPECT]=fee
    optimum=min(costs.values())
    best=[k for k,v in costs.items() if v==optimum]
    offers=[Offer(n,2,error=c/100,loss=c/100,belief=1-c/100,samples=100)
            for n,c in costs.items() if n!=INSPECT]
    # Reserve the complete inspection plan when comparing actions. Debit
    # only the first phase now and release four units for the second phase.
    offers.append(Offer(INSPECT,fee+2,error=0.,loss=0.,info=error/50,samples=100))
    scene.ask(f'Report favors {cue} · {error}% error · inspect for {fee} extra units or risk a 100-unit mistake',
              offers,best,budget=100)
    step=scene.steps[-1]
    step.ledger=tuple((score,work-4 if name==INSPECT else work,name,vec)
                      for score,work,name,vec in step.ledger)
    step.challenge=dict(axis='Evidence purchase',split='shifted' if shifted else 'development',
                        expectedCosts=costs,truth=correct)
    # An inspection consumes the first search (3), its own fee minus 2,
    # a new search (2), and the final action (2). Total extra work is fee.
    remaining=100-step.charge-(fee-2)
    follow=[Offer(n,2,error=float(n!=correct),loss=.02 if n==correct else .98,
                  belief=float(n==correct),samples=100) for n in choices]
    scene.ask('Read the independent record and commit',follow,correct,budget=remaining,capacity=100)
    step.followup=scene.steps.pop()
