"""Fixed-formula replay. No feedback to the search population."""
import json
from collections import Counter
from pathlib import Path
from statistics import mean
from checks import compile_suite, catalog, evaluate
from engine import version, serialize
from formula import Formula

def replay(snapshot,count=50):
    if snapshot['version']!=version():
        # Engine-only upgrades may retain the same fixtures. Verify the entire
        # saved decision transcript before replaying a previous leader.
        rows=catalog()
        combined={r['id']:[] for r in rows}
        for seed in snapshot['seeds']:
            for k,v in compile_suite(rows,seed).items():
                combined[k].extend(v)
        f=Formula.parse(snapshot['leader']['formula'])
        if json.loads(json.dumps(evaluate(f,combined,True)))!=snapshot['traces']:
            raise RuntimeError('Use the source revision matching this snapshot')
    choices=[snapshot['baseline'],snapshot['leader']]
    if snapshot.get('finalist'):
        choices.append(next(x for x in snapshot['records'] if x['id']==snapshot['finalist']['id']))
    formulas={x['id']:Formula.parse(x['formula']) for x in choices}
    rows=catalog()
    runs={key:[] for key in formulas}
    for seed in range(81000000,81000000+count):
        panel=compile_suite(rows,seed)
        for key,f in formulas.items():
            failed=[k for k,ok in evaluate(f,panel).items() if not ok]
            runs[key].append(dict(seed=seed,passed=len(rows)-len(failed),failed=failed))
    out=[]
    for key,data in runs.items():
        scores=[r['passed'] for r in data]
        metrics=dict(average=mean(scores),minimum=min(scores),maximum=max(scores),
                     perfect=scores.count(644),failures=dict(Counter(k for r in data for k in r['failed'])))
        out.append(dict(**serialize(formulas[key]),metrics=metrics,trials=data))
        print(key,metrics['average'],metrics['minimum'],metrics['maximum'],metrics['perfect'],
              Counter(metrics['failures']).most_common(5))
    return out

if __name__=='__main__':
    snapshot=json.loads(Path('results/initial-live.json').read_text())
    Path('results/reliability.json').write_text(json.dumps(replay(snapshot),indent=2))
