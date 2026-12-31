"""Choose between two program searches using only current visible rows."""
from itertools import combinations
from time import monotonic
import json
from random import Random
from objective import Offer,Frame,decide
from programs import generate,inputs,differences,label
from transfer import crossfit

def propose(bank,bits,seen):
    # Conditional MDL. Minimize empirical error, then program size.
    return min(bank,key=lambda k:(differences(k,bits,seen),bank[k].nodes,k))

def assess(bank,bits,seen):
    chosen=propose(bank,bits,seen)
    misses=0
    for i in seen:
        remaining=[j for j in seen if j!=i]
        guess=propose(bank,label(bits,remaining),remaining)
        misses+=differences(guess,bits,[i])
    return chosen,misses/len(seen)

def compete(banks,spent,bits,seen):
    offers=[]
    proposals=[]
    for name,bank in banks.items():
        k,err=assess(bank,bits,seen)
        proposals.append(k)
        e=bank[k]
        miss=differences(k,bits,seen)/len(seen)
        offers.append(Offer(name,e.nodes,error=err,bits=4*e.nodes,belief=1-err,
                            mismatch=miss,loss=.5*miss+.5*err,samples=len(seen),
                            reuse=0 if not offers else max(0.,offers[0].error-err)))
    # Count all constructors, including duplicates, and an extra unit per
    # program fit for all inner folds and both final fits.
    search=spent+(len(seen)+1)*sum(map(len,banks.values()))
    f=Frame(search+128,search+128,frozenset(banks))
    d=decide(f,offers,search,revision=7)
    return dict(zip(banks,proposals)),[o.error for o in offers],d

def run():
    x,y,z=[e.table for e in inputs()]
    lib,_,_=crossfit([x^y,y^z])
    sources=lib.freeze()
    banks={}
    spent=0
    for name,cache in [('bare',{}),('library',sources)]:
        banks[name],cost=generate(96,cache)
        spent+=cost
    families={'related':sorted({v for m,n in ((x^y,z),(y^z,x))
                                for v in (m&n,m|n,(255^m)&n,(255^m)|n,m^n)}),
              'unrelated':sorted({(a&b)|c for a,b,c in ((x,y,z),(x,z,y),(y,z,x))}),
              'novel':sorted({(a&b)^(c|a) for a,b,c in ((x,y,z),(x,z,y),(y,z,x),(z,y,x))}),
              'random':[]}
    for family,tasks in families.items():
        for seed in range(360):
            mask=tasks[seed%len(tasks)] if tasks else Random(240000+seed).randrange(256)
            order=Random(230000+seed).sample(range(8),8)
            for visible in (4,6):
                seen,test=order[:visible],order[visible:]
                proposals,errors,d=compete(banks,spent,label(mask,seen),seen)
                for name,k in [*proposals.items(),('gate',proposals.get(d.name))]:
                    work=banks[name][k].nodes if name!='gate' else d.spent
                    if name!='gate':
                        work+=96+len(banks[name])
                    yield dict(method=name,task=family,visible=visible,seed=seed,
                               mask=mask,chosen=k,test=test,n=len(test),spent=work,
                               gate=d.name,errors=errors,correct=0 if k is None else
                               len(test)-differences(k,mask,test))

if __name__=='__main__':
    t=monotonic()
    with open('results/gate.jsonl','w') as out:
        for row in run():
            print(json.dumps(row),file=out)
    print('seconds',monotonic()-t)
