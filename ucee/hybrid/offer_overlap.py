"""Count identical visible menus in practice and evaluation without grading them."""
import argparse
from collections import Counter
import gzip
import json
from pathlib import Path

from checks import catalog
from nextlab.grading import Problem, compile_panel
from .practice import PRACTICE


def signature(menu):
    # Compare at the precision of the actual observation. Ignore action names
    # and ordering. Include duplicate options, their work and all attributes.
    return tuple(sorted((work,tuple(float(f'{x:.9g}') for x in v)) for work,v in menu))


def frequency(folder):
    counts = Counter()
    for seed in PRACTICE:
        with gzip.open(folder/f'practice-{seed}.json.gz','rt') as f:
            counts.update(signature(m) for m,_,_ in json.load(f) if len(m)>1)
    return counts


def audit(folder,seeds,reports=None):
    known = frequency(folder)
    counts = Counter()
    affected = set()
    unique = set()
    scores = {}
    reports = reports or {}
    for report in reports.values():
        if [r['seed'] for r in report['runs']]!=list(seeds):
            raise ValueError('Audit and score use different seeds')
    for seed in seeds:
        failed = {name:next(r for r in report['runs'] if r['seed']==seed)['kev']['failed']
                  for name,report in reports.items()}
        if reports:
            reference = next(iter(reports.values()))
            control = next(r for r in reference['runs'] if r['seed']==seed)
            failed.update({name:control[name]['failed'] for name in ('formula','uniform')})
        for key,_,_,trials in compile_panel(catalog(),seed):
            families = Counter(family for family,_ in trials)
            for family,trial in trials:
                if isinstance(trial,Problem) or trial.forced or len(trial.ledger)<2:
                    continue
                counts['initialMenus'] += 1
                visits = known[signature([(w,v) for _,w,_,v in trial.ledger])]
                # The stored report identifies failures by (seed, ID, family).
                # Score only unambiguous individual trials. Exclude followups
                # even when the selected action never requested one.
                if families[family]==1 and trial.followup is None:
                    bucket = 'unseen' if visits==0 else 'once' if visits==1 else 'repeated'
                    group = scores.setdefault(bucket,dict(trials=0,correct=Counter()))
                    group['trials'] += 1
                    for name,misses in failed.items():
                        group['correct'][name] += int(family not in misses.get(key,()))
                if visits:
                    counts['seenInPractice'] += 1
                    affected.add(key)
                    if visits==1:
                        counts['seenOnce'] += 1
                        unique.add(key)
    return dict(seeds=seeds,known=len(known),singleTrials=scores,affectedIds=sorted(affected),
                uniqueAffectedIds=sorted(unique),**counts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('seeds',type=int,nargs=3)
    parser.add_argument('--reports',type=Path,nargs='+',default=[])
    args = parser.parse_args()
    reports = {p.stem:json.loads(p.read_text()) for p in args.reports}
    print(json.dumps(audit(args.folder,args.seeds,reports)))


if __name__=='__main__':
    main()
