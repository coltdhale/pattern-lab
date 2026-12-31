"""Cross-fit on source relations before testing new three-input functions."""
from random import Random
from time import monotonic
import json
from programs import inputs,generate,select,differences,label,Library

def crossfit(sources):
    words,cost=generate(65536)
    lib=Library()
    history=[]
    for task,target in enumerate(sources):
        folds=[]
        for hold in range(8):
            seen=[i for i in range(8) if i!=hold]
            visible=label(target,seen)
            chosen,_=select(words,cost,visible,seen[:5],seen[5:],{},7)
            prior=min(inputs(),key=lambda e:differences(e.table,visible,seen))
            gain=differences(prior.table,target,[hold])-differences(chosen,target,[hold])
            folds.append(dict(row=hold,proposal=chosen,prior=prior.table,gain=gain))
        # Refit on all examples after the leave-one-out evaluation of the procedure.
        chosen,_=select(words,cost,target,range(6),range(6,8),{},7)
        net=sum(f['gain'] for f in folds)/8-words[chosen].nodes/256
        history.append(dict(task=task,fit=chosen,net=net,folds=folds))
        if net>0 and words[chosen].nodes>1:
            lib.store(words,chosen,net,'crossfit-'+str(task))
    return lib,history,cost

def run():
    x,y,z=[e.table for e in inputs()]
    lib,history,cost=crossfit([x^y,y^z])
    frozen=lib.freeze()
    with open('results/crossfit.json','w') as out:
        json.dump(dict(entries=lib.entries,history=history,source_generation=cost),out,indent=2)
    print('validated',frozen,flush=True)
    families={'related':sorted({v for m,n in ((x^y,z),(y^z,x))
                                for v in (m&n,m|n,(255^m)&n,(255^m)|n,m^n)}),
              'unrelated':sorted({(a&b)|c for a,b,c in ((x,y,z),(x,z,y),(y,z,x))}),
              'random':[]}
    assert not set(frozen).intersection(families['related']+families['unrelated'])
    for method,cache in [('bare',{}),('library',frozen),('sham',dict(zip((3,15),frozen.values()))),
                         ('no-credit',{k:0. for k in frozen})]:
        for limit in (24,96,384):
            bank,spent=generate(limit,cache)
            for family,tasks in families.items():
                for seed in range(180):
                    mask=tasks[seed%len(tasks)] if tasks else Random(140000+seed).randrange(256)
                    order=Random(130000+seed).sample(range(8),8)
                    for visible in (4,6):
                        train,val,test=order[:visible-2],order[visible-2:visible],order[visible:]
                        chosen,d=select(bank,spent,label(mask,train+val),train,val,cache,7)
                        yield dict(method=method,task=family,limit=limit,visible=visible,seed=seed,
                                   mask=mask,chosen=chosen,test=test,n=len(test),spent=d.spent,
                                   available=len(bank),credit=any(e in cache for e in bank[chosen].parents),
                                   hit=mask in bank,correct=len(test)-differences(chosen,mask,test))

if __name__=='__main__':
    t=monotonic()
    with open('results/transfer.jsonl','w') as out:
        for row in run():
            print(json.dumps(row),file=out)
    print('seconds',monotonic()-t)
