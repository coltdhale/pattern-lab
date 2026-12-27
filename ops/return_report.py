"""Publish only verified, paired development counts from private return trials."""
import argparse
import json
from pathlib import Path

if __package__:
    from . import lineage
else:
    import lineage


STAGES = ('reached_room', 'reached_item', 'acquired', 'returned', 'success')


def summarize(report, labels):
    probes = report['probes']
    if len(probes['cases']) != len(labels) or not labels:
        raise ValueError('Missing assignments')
    groups = {}
    for case, (target, success, steps) in zip(probes['cases'], labels):
        if (not 1 <= case['feasible_steps'] <= probes['deadline'] or
                not 1 <= steps <= probes['deadline'] or
                case['success'] != success or case['steps'] != steps):
            raise ValueError('Probe does not match the verified journal')
        keys = [case['kind']]
        if case['kind'] == 'far':
            keys.append('far/'+target)
        for group in keys:
            bucket = groups.setdefault(group, dict(assigned=0, stages=[0]*len(STAGES),
                                                   first_progress=0, wrong=0, choices=0))
            bucket['assigned'] += 1
            for i, stage in enumerate(STAGES):
                bucket['stages'][i] += int(case[stage])
            bucket['first_progress'] += int(case['first_progress'])
            bucket['wrong'] += int(case['wrong_exchange'])
            bucket['choices'] += steps
    for kind, totals in probes['totals'].items():
        if (groups[kind]['assigned'] != totals['assigned'] or
                groups[kind]['stages'] != [totals[k] for k in STAGES]):
            raise ValueError('Inconsistent aggregate counts')
    return groups


def read_labels(report):
    name = report['snapshot']
    manifest = lineage.verify(name)
    if manifest['variant'] != report['variant'] or manifest['steps'] != report['start'] + report['choices']:
        raise ValueError('Snapshot mismatch')
    labels = []
    steps = 0
    with (lineage.VAULT/name/'actions.jsonl').open() as journal:
        for event in map(json.loads, journal):
            if event.get('topic') != 'Playground':
                continue
            if event['assigned_case'] != len(labels):
                raise ValueError('Assignment out of order')
            steps += 1
            if event['success'] is not None:
                target, = [s[7:] for s in event['observation']['symbols'] if s.startswith('wanted/')]
                labels.append((target, event['success'], steps))
                steps = 0
    if steps or sum(n for _,_,n in labels) != report['choices']:
        raise ValueError('Incomplete journal')
    return labels, manifest['lineage'][-1]['digest']


def paired(files):
    schedules = {}
    parent = None
    for label, path in files:
        report = json.loads(Path(path).read_text())
        labels, digest = read_labels(report)
        parent = parent or digest
        probes = report['probes']
        key = str(probes['seed'])
        schedule = schedules.setdefault(key, dict(schedule=probes['schedule'], runs={}))
        if digest != parent or schedule['schedule'] != probes['schedule'] or label in schedule['runs']:
            raise ValueError('Mismatch or duplicate in paired schedules')
        run = dict(groups=summarize(report, labels), choices=report['choices'],
                   definitions=report['definitions'], bytes=report['bytes'])
        if report.get('interference'):
            run['omitted'] = report['interference']['observations']
        schedule['runs'][label] = run
    return schedules


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reports', nargs='+', help='One label=summary.json per arm and schedule')
    paths = [arg.split('=', 1) for arg in parser.parse_args().reports]
    print(json.dumps(paired(paths), indent=2, sort_keys=True))
