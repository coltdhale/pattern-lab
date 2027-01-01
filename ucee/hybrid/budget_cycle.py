"""Repeat cost experiments on separate replicas, then compare the stored grades."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path

from checks import catalog
from nextlab.grading import PRIMARY
from pattern_lab.isolation import MAX_REPORT, receive
from .offer_cycle import SHIFT, check, run
from .kev_panel import digest

ROUNDS = ('pooled','focused','priced','bounded','tempered','information','supported')
RECHECK = ('bounded','information','supported')
WORK = ('cache','deadlines','stopping')


def read(file):
    return json.loads(file.read_text())


def compare(report, anchor):
    """Score complete requirements separately from individual procedure trials."""
    scores = report['kev']
    missed = set(scores['failed'])
    old = set(anchor['kev']['failed'])
    families = {}
    for name in WORK:
        totals = Counter()
        for r in report['runs']:
            totals.update(r['kev']['families'][name])
        families[name] = {k:totals[k] for k in ('steps','successful','spent')}
    return dict(passed=scores['passed'],hard=scores['hard'],perSeed=scores['perSeed'],
                offerSuccesses=scores['offerSuccesses'],offerTrials=scores['offerTrials'],
                gained=sorted(old-missed),lost=sorted(missed-old),
                efficiency=scores['axes']['Efficiency'],families=families,
                correct=sum(x['successful'] for x in families.values()),
                trials=sum(x['steps'] for x in families.values()),
                work=sum(x['spent'] for x in families.values()),
                efficiencyPerSeed=[r['kev']['axes']['Efficiency']['passed'] for r in report['runs']],
                allWork=sum(f['spent'] for r in report['runs'] for f in r['kev']['families'].values()))


def summarize(folder,anchor,events,shift=SHIFT):
    profiles = {'calibrated':digest(read(anchor))}
    for name in ROUNDS:
        profiles[name] = digest(read(folder/(name+'-profile.json')))
    summary = dict(events=events,profiles=profiles)
    columns = {}
    for group,seeds,models,suffix in [('primary',PRIMARY,ROUNDS,''),('shift',shift,RECHECK,'-shift')]:
        results = {}
        baseline = read(folder/('calibrated'+suffix+'.json'))
        for name in ('calibrated',*models):
            label = name+suffix
            report = read(folder/(label+'.json'))
            check(report,seeds,events)
            if any(r['profileDigest']!=profiles[name] for r in report['runs']):
                raise ValueError('Unmatched profile for '+label)
            if (report['formula']!=baseline['formula'] or report['uniform']!=baseline['uniform']):
                raise ValueError('The comparison controls changed')
            columns[label] = report['kev']
            results[name] = compare(report,baseline)
        summary[group] = dict(seeds=seeds,results=results)
    with (folder/'criteria.csv').open('x',newline='') as f:
        writer = csv.writer(f,lineterminator='\n')
        writer.writerow(['id','axis','requirement',*columns])
        for row in catalog():
            key = row['id']
            writer.writerow([key,row['axis'],row['requirement'],
                             *('hard' if key in r['hard'] else 'miss' if key in r['failed'] else 'pass'
                               for r in columns.values())])
    with (folder/'summary.json').open('x') as out:
        json.dump(summary,out,indent=2)
        out.write('\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image',type=Path)
    parser.add_argument('folder',type=Path)
    parser.add_argument('--scratch',type=Path)
    parser.add_argument('--jobs',type=int,choices=(1,2,3),default=1)
    parser.add_argument('--anchor',type=Path,default=Path('../experiments/offer-transfer/calibrated-profile.json'))
    parser.add_argument('--shift',type=int,nargs=3,default=SHIFT)
    args = parser.parse_args()
    folder,anchor = args.folder,args.anchor
    if len(set(args.shift))!=3 or set(args.shift).intersection(PRIMARY):
        parser.error('Use three different shift seeds outside the primary panel')
    with args.image.open('rb') as image:
        events = json.loads(receive(image,MAX_REPORT))['events']
    folder.mkdir(mode=0o700)
    run('practice',folder)
    run('budget_practice',folder)
    profiles = {'calibrated':anchor}
    for name in ROUNDS:
        target = profiles[name] = folder/(name+'-profile.json')
        if name=='supported':
            run('budget_support',folder,profiles['information'],target)
        elif name in ('bounded','information'):
            run('budget_search',profiles['focused'],target,*(['--information'] if name=='information' else []))
        elif name=='priced':
            run('budget_price',folder,anchor,profiles['focused'],target)
        else:
            switches = [] if name=='pooled' else ['--extra']
            if name=='tempered':
                switches.append('--tempered')
            run('fit_budget',folder,anchor,target,*switches)
    for modes,suffix,seeds in [(ROUNDS,'',PRIMARY),(RECHECK,'-shift',args.shift)]:
        for name in ('calibrated',*modes):
            run('kev_panel','--image',args.image,'--mode','calibrated','--profile',profiles[name],
                '--scratch',args.scratch or folder,'--jobs',args.jobs,'--seeds',*seeds,
                '--output',folder/(name+suffix+'.json'))
    summarize(folder,anchor,events,args.shift)


if __name__=='__main__':
    main()
