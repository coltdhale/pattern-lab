"""Independent audit of a frozen downloaded equation, with paired differences."""
import json
from math import sqrt
from pathlib import Path
from statistics import mean, stdev
from engine import serialize, version
from formula import Formula
from reliability import replay
from rollout import dispatch

def run(snapshot):
    if snapshot['version']!=version():
        raise ValueError('Use the matching archived source tree')
    f=Formula.parse(snapshot['leader']['formula'])
    baseline=Formula()
    outcomes=[]
    for seed in range(790000,792000):
        outcomes.append(dict(leader=dispatch(f,seed),baseline=dispatch(baseline,seed)))
    metrics={}
    for k in ['value','deliveries','spent','rests']:
        differences=[r['leader'][k]-r['baseline'][k] for r in outcomes]
        se=stdev(differences)/sqrt(len(differences))
        metrics[k]=dict(leader=mean(r['leader'][k] for r in outcomes),
                        baseline=mean(r['baseline'][k] for r in outcomes),
                        delta=mean(differences),normal95=[mean(differences)+q*se for q in (-1.96,1.96)])
    output=dict(**serialize(f),metrics=metrics,episodes=len(outcomes),trials=outcomes)
    print(output['id'],metrics,flush=True)
    Path('results/paired-delivery.json').write_text(json.dumps(output))
    frozen={**snapshot}
    frozen.pop('finalist',None)
    Path('results/repeated-simulation.json').write_text(json.dumps(replay(frozen,50)))

if __name__=='__main__':
    run(json.loads(Path('results/verified.json').read_text()))
