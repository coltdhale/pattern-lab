"""Find exact collisions in the observable choices across every fixed seed."""
from collections import defaultdict
from time import monotonic
import json
from pathlib import Path
from engine import SEED, TIE_SEEDS, version
from checks import catalog,compile_suite

def main():
    start=monotonic()
    rows=catalog()
    seeds=(SEED,SEED+1,SEED+2,*TIE_SEEDS)
    seen=defaultdict(list)
    total=0
    for seed in seeds:
        for key,steps in compile_suite(rows,seed).items():
            for s in [*steps,*(step.followup for step in steps if step.followup)]:
                total+=1
                if not set(s.expected)&({n for _,_,n,_ in s.ledger}|{s.forced}):
                    raise ValueError((seed,key,s.scene,'no eligible answer'))
                if s.ledger:
                    inputs=tuple(sorted((w,n,v) for _,w,n,v in s.ledger))
                    seen[inputs].append((key,seed,s.expected))
    conflict=[v for v in seen.values() if len(v)>1 and not set.intersection(*(set(x[2]) for x in v))]
    report=dict(version=version(),seeds=seeds,stepsIncludingBranches=total,
                distinctLedgers=len(seen),conflicts=conflict,seconds=round(monotonic()-start,3))
    Path('results/transfer-consistency.json').write_text(json.dumps(report))
    print(total,'steps including branches,',len(seen),'distinct ledgers,',len(conflict),'direct conflicts')
    return int(bool(conflict))

if __name__=='__main__':
    raise SystemExit(main())
