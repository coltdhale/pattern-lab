"""Out-of-search comparison. Preserve complete results. Never retrain from this panel."""
from pathlib import Path
import json
from statistics import mean
from evolve import prepare,measure
from engine import serialize
from formula import Formula

def main():
    snapshot=json.loads(Path('results/lab-snapshot.json').read_text())
    leader=Formula.parse(snapshot['leader']['formula'])
    baseline=Formula()
    records=[]
    for seed in (21041,21042,21043,21044,21045):
        # Distinct generated instances of the historical four-task pilot.
        # Boolean targets are a fixed partition, not new task families.
        panel=prepare('test',seed)
        for f in (baseline,leader):
            raw=[]
            aggregate=measure(f,panel,raw)
            records.append(dict(seed=seed,formula=serialize(f),scores=aggregate,decisions=raw))
    Path('results/diagnostic.json').write_text(json.dumps(records))
    for f in (baseline,leader):
        key=serialize(f)['id']
        metrics=[r['scores']['metrics'] for r in records if r['formula']['id']==key]
        print(key,{k:round(mean(r[k] for r in metrics),5) for k in metrics[0]})

if __name__=='__main__':
    main()
