"""Replicate the first stream and evaluate frozen policies on new tasks."""
from random import Random
from time import monotonic
from collections import Counter, defaultdict
import json
from sequence import Predictor
from stream_run import stream

def unseen(seed):
    rng=Random(seed+3000)
    motifs=[[rng.randrange(2) for _ in range(k)] for k in (5,9,7,11)]
    for phase,index in enumerate((0,1,1,2,0,3,3)):
        pattern=motifs[index]
        for j in range(200):
            y=pattern[j%len(pattern)]
            yield phase, y ^ int(phase==2 and rng.random()<.15)

def evaluate(seed,source,raw):
    models={k:Predictor() for k in ('v5','v7','with-mix')}
    totals=defaultdict(Counter)
    for phase,y in source(seed):
        if y is None:
            continue
        ps={}
        chosen={}
        cap=12 if phase==6 else 39
        for name,m in models.items():
            # One of the slots is spent computing the mixture candidate.
            m.issue(cap-int(name=='with-mix'))
            if name=='v5':
                ps.update(m.baselines())
            p,d=m.predict(5 if name=='v5' else 7, ensemble=name=='with-mix')
            ps[name]=p
            chosen[name]=[d.name,d.spent]
            assert d.spent<=cap+13
        print(json.dumps([source.__name__,seed,phase,m.total,y,ps,chosen],separators=(',',':')),file=raw)
        for name,p in ps.items():
            bucket=totals[phase,name]
            bucket['correct']+=int((p>=.5)==y)
            bucket['n']+=1
            bucket['brier']+=(y-p)**2
            if name in chosen:
                bucket['spent']+=chosen[name][1]
                bucket['mixture']+=int(chosen[name][0]=='mix')
        for m in models.values():
            m.observe(y)
    for (phase,name),row in totals.items():
        row['brier']/=row['n']
        yield dict(task=source.__name__,seed=seed,phase=phase,method=name,**row)

if __name__=='__main__':
    start=monotonic()
    with open('results/forecast.jsonl','w') as out:
        for source,n in [(stream,10),(unseen,20)]:
            with open('results/'+source.__name__+'-forecasts.jsonl','w') as raw:
                for seed in range(n):
                    for row in evaluate(seed,source,raw):
                        print(json.dumps(row),file=out)
            out.flush()
            print(source.__name__,monotonic()-start,flush=True)
