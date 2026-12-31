"""Separate discovery, qualification and frozen evaluation."""
from random import Random
from time import monotonic
import json
from programs import generate,inputs,Library,select,differences,label,combine

def score(k,mask,test):
    return 0 if k is None else len(test)-differences(k,mask,test)


def qualify():
    # Learn two relations by synthesis. Only input atoms and Boolean
    # connectives are in the search space, never a supplied XOR instruction.
    source=[a.table^b.table for a,b in zip(inputs(),inputs()[1:])]
    library=Library()
    words,spent=generate(65536)
    assert len(words)==256
    for i,mask in enumerate(source):
        train=(0,1,2,3,4,7)
        valid=(5,6)
        chosen,_=select(words,spent,mask,train,valid,{},5)
        library.learn(words,chosen,(mask,train),valid,'train-'+str(i))
    return library,spent


def trial(seed,mask,random_task,cache,method,words,cost):
    rng=Random(seed)
    order=rng.sample(range(8),8)
    train,validation,test=order[:4],order[4:6],order[6:]
    revealed=label(mask,train+validation)
    if method=='uniform':
        # Equal prior over all 256 functions implies exactly 1/2 on
        # every unobserved entry. Seeded draws make the finite null visible.
        chosen=rng.randrange(256)
        nodes=0
    elif method=='fit':
        chosen=min(words,key=lambda k:(differences(k,revealed,train+validation),words[k].nodes,k))
        nodes=words[chosen].nodes
    else:
        chosen,d=select(words,cost,revealed,train,validation,cache,6 if '6' in method else 5)
        nodes=d.spent-cost
    return dict(seed=seed,target=mask,task='random' if random_task else 'structured',
                visible=order[:6],method=method,selected=chosen,search=cost,
                nodes=nodes,available=len(words),correct=score(chosen,mask,test),n=len(test))


if __name__=='__main__':
    t=monotonic()
    library,spent=qualify()
    frozen=library.freeze()
    with open('results/library.json','w') as out:
        json.dump(dict(entries=library.entries,validated=frozen,generation=spent),out,indent=2)
    x,y,z=[e.table for e in inputs()]
    structured=list(dict.fromkeys([v for m,n in ((x^y,z),(y^z,x))
                                   for v in (m&n,m|n,(255^m)&n,(255^m)|n,m^n)]))
    assert not set(structured)&set(frozen)
    with open('results/discovery.jsonl','w') as out:
        for method in ['uniform','fit','v5','v6','v5-library','v6-library','v6-sham','flat']:
            # Sham entries are unrelated primitives with the same credit.
            cache=(frozen if 'library' in method else
                   dict(zip([3,15],frozen.values())) if method=='v6-sham' else {})
            words,cost=generate(0 if method=='uniform' else 96,cache,1 if method=='flat' else 8)
            for seed in range(3300):
                random_task=seed>=300
                mask=Random(70000+seed).randrange(256) if random_task else structured[seed%len(structured)]
                print(json.dumps(trial(seed,mask,random_task,cache,method,words,cost)),file=out)
    print('seconds',monotonic()-t)
