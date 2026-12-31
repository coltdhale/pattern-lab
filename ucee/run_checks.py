"""Replay one or more automated scenario proxies for an exported equation."""
import argparse
import json
from pathlib import Path
from checks import catalog,compile_suite,evaluate
from engine import SEED,serialize,version
from formula import Formula

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--formula',type=Path,help='Snapshot, saved equation, or raw formula object')
    parser.add_argument('--id',action='append',help='e.g. U27-03 (repeatable)')
    parser.add_argument('--seed',action='append',type=int)
    parser.add_argument('--rescore',action='store_true',help='Apply the current suite to an archived formula')
    parser.add_argument('--details',action='store_true',help='Show all decisions with scores')
    args=parser.parse_args()
    export=json.loads(args.formula.read_text()) if args.formula else {}
    recorded=export.get('suite') or export.get('version')
    item=export.get('leader',export)
    guided='candidate' in item
    if guided:
        from nextlab.model import Candidate
        from nextlab.grading import evaluate as expanded
        from nextlab.search import version as guided_version
    target=guided_version() if guided else version()
    if recorded and recorded!=target and not args.rescore:
        parser.error('Suite revision differs. Use the matching source or --rescore for a new measurement.')
    if guided:
        f=Candidate.parse(item['candidate'])
        identity=f.identity
    else:
        f=Formula.parse(item.get('formula',item)) if args.formula else Formula()
        identity=serialize(f)['id']
    if item.get('id') and item['id']!=identity:
        parser.error('Equation and recorded ID disagree')
    rows=catalog()
    selected=set(args.id or (row['id'] for row in rows))
    invalid=selected.difference(r['id'] for r in rows)
    if invalid:
        parser.error('Unknown scenario ID '+', '.join(sorted(invalid)))
    rows=[r for r in rows if r['id'] in selected]
    seeds=args.seed or export.get('seeds') or [SEED,SEED+1,SEED+2]
    if not 1<=len(seeds)<=64:
        parser.error('Choose between one and 64 seeds')
    if guided:
        trace=[] if args.details or args.id else None
        report=expanded(rows,[f],seeds,trace=trace)[0]
        for step in trace or []:
            print(json.dumps(step))
        print(json.dumps(dict(equation=identity,seeds=seeds,passed=report['passed'],total=len(rows),
                              failed=sorted(report['failed']),scope='guided simulation')))
        return int(bool(report['failed']))
    failed=set()
    for seed in seeds:
        panel=compile_suite(rows,seed)
        outcome=evaluate(f,panel)
        failed.update(k for k,v in outcome.items() if not v)
        if args.details or args.id:
            for key,trace in evaluate(f,panel,detail=True).items():
                print(json.dumps(dict(seed=seed,id=key,passed=outcome[key],steps=trace)))
    print(json.dumps(dict(equation=serialize(f)['id'],seeds=seeds,passed=len(rows)-len(failed),
                          total=len(rows),failed=sorted(failed),scope='simulation')))
    return int(bool(failed))

if __name__=='__main__':
    raise SystemExit(main())
