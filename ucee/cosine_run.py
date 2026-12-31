"""Comparison of retrieval policies. Higher scores allow more reuse.
No source label or family identifier reaches the retrieval policy.
"""
from time import monotonic
from random import Random
import json
from objective import Frame,Offer,decide
from programs import generate,inputs,label,differences,select
from similarity import match,structural
from transfer import crossfit

def policies(lib,bits,observed):
    similarities=match(lib,bits,observed)
    yield 'bare',{},similarities
    yield 'always',lib,similarities
    # Soft modulation isolates the change in reuse value from changes in enumeration.
    yield 'soft',{k:v*max(0.,similarities[k]) for k,v in lib.items()},similarities
    for name,threshold in [('positive',0.),('half',.5)]:
        yield name,{k:v*similarities[k] for k,v in lib.items()
                    if similarities[k]>threshold},similarities
    gradients=structural(lib,bits,observed)
    for name,threshold in [('change',0.),('change-half',.5)]:
        yield name,{k:v*gradients[k] for k,v in lib.items() if gradients[k]>threshold},gradients
    # A deliberately wrong memory index tests whether the key matters.
    rotated=list(similarities.values())[::-1]
    yield 'wrong-key',{k:v*s for (k,v),s in zip(lib.items(),rotated) if s>0.},similarities

def run():
    x,y,z=[e.table for e in inputs()]
    library,_,_=crossfit([x^y,y^z])
    frozen=library.freeze()
    # Enumerate every possible mask of six and four observed labels rather than
    # inflating the number of independent tasks by repeatedly sampling a split.
    from itertools import combinations
    families={'related':sorted({v for m,n in ((x^y,z),(y^z,x))
                                for v in (m&n,m|n,(255^m)&n,(255^m)|n,m^n)}),
              'unrelated':sorted({(a&b)|c for a,b,c in ((x,y,z),(x,z,y),(y,z,x))}),
              'novel':sorted({(a&b)^(c|a) for a,b,c in ((x,y,z),(x,z,y),(y,z,x),(z,y,x))}),
              'random':[Random(340000+seed).randrange(256) for seed in range(24)]}
    for family,tasks in families.items():
        for seed,mask in enumerate(tasks):
            for n in (4,6):
                for subset in combinations(range(8),n):
                    seen=list(subset)
                    Random(47000+sum(1<<i for i in seen)).shuffle(seen)
                    test=[i for i in range(8) if i not in seen]
                    bits=label(mask,seen)
                    for method,cache,sims in policies(frozen,bits,seen):
                        # Match total search cost. Each comparison consumes one attempt.
                        overhead=0 if method in ('bare','always') else len(frozen)
                        words,spent=generate(96-overhead,cache)
                        chosen,d=select(words,spent+overhead,bits,seen[:-2],seen[-2:],cache,7)
                        yield dict(task=family,seed=seed,mask=mask,visible=n,seen=seen,method=method,
                                   similarity=list(sims.values()),recalled=list(cache),chosen=chosen,
                                   spent=d.spent,n=len(test),correct=len(test)-differences(chosen,mask,test))

if __name__=='__main__':
    t=monotonic()
    with open('results/cosine.jsonl','w') as out:
        for row in run():
            print(json.dumps(row),file=out)
    print('seconds',monotonic()-t)
