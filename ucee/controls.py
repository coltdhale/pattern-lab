"""Measure how much this battery can distinguish using simple fixed policies."""
import json
from pathlib import Path
from collections import Counter
from checks import catalog,compile_suite,evaluate
from formula import Formula
from engine import SEED

def main():
    rows=catalog()
    leader=Formula.parse(json.loads(Path('results/lab-snapshot.json').read_text())['leader']['formula'])
    panel=compile_suite(rows,SEED)
    for seed in (SEED+1,SEED+2):
        for k,steps in compile_suite(rows,seed).items():
            panel[k].extend(steps)
    policies={'initial':Formula(),'goal-only':Formula(tuple(int(i==5) for i in range(11))),
              'cost-only':Formula(tuple(int(i==8) for i in range(11))),
              'goal-and-prediction':Formula(tuple(float(i==5)+.1*(i==0) for i in range(11))),
              'leader':leader}
    results={}
    for name,f in policies.items():
        output=evaluate(f,panel)
        results[name]=dict(passed=sum(output.values()),failed=[k for k,v in output.items() if not v],
                           by_type=Counter(r['fixture'] for r in rows if output[r['id']]))
        print(name,results[name]['passed'])
    results['all']=Counter(r['fixture'] for r in rows)
    Path('results/controls.json').write_text(json.dumps(results,indent=2))

if __name__=='__main__':
    main()
