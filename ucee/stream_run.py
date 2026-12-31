import os,json,time,random
from objective import WEIGHTS,TERMS
from sequence import Predictor

PHASES=('101','101110','noise','011','101','1100101','low','absent')
def stream(seed):
    rng=random.Random(seed)
    for i,phase in enumerate(PHASES):
        pattern=('101','101110','101110','011','101','1100101','1100101','101')[i]
        for j in range(200):
            x=int(pattern[j%len(pattern)])
            yield i,None if phase=='absent' else x ^ int(phase=='noise' and rng.random()<.1)

def run(seed,config,records):
    version=5 if config=='v5' else 6
    weights=tuple(0. if config=='no-'+term else w for term,w in zip(TERMS,WEIGHTS))
    m=Predictor()
    totals={}
    for i,y in stream(seed):
        absent=y is None
        if absent:
            assert m.total==1400
            continue
        m.issue(12 if i==6 else 39)
        forecasts=m.baselines() if config=='v5' else {}
        p,d=m.predict(version,weights,config=='adaptive')
        forecasts[config]=p
        if records is not None:
            print(json.dumps([seed,i,m.total,y,m.selected,p,d.spent,forecasts]),file=records)
        for method,value in forecasts.items():
            stats=totals.setdefault((method,i),[0,0,0.])
            stats[0]+=1
            stats[1]+=int((value>=.5)==y)
            stats[2]+=(value-y)**2
        m.observe(y)
    return [dict(seed=seed,method=k,phase=i,n=n,correct=hit,brier=error/n)
            for (k,i),(n,hit,error) in totals.items()]

if __name__=='__main__':
    with open('results/sequence.jsonl','w') as out, open('results/predictions.jsonl','w') as records:
        for config in ('v5','v6','adaptive',*('no-'+k for k in TERMS)):
            start=time.monotonic()
            for seed in range(10):
                for row in run(seed,config,records if config in ('v5','v6','adaptive') else None):
                    print(json.dumps(row),file=out)
            print(config,round(time.monotonic()-start,3),flush=True)
            out.flush()
