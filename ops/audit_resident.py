"""Reconstruct outcomes from verified private checkpoints. Emit aggregate counts only."""
import argparse
from collections import Counter, defaultdict
from copy import deepcopy
import json
from statistics import median

if __package__:
    from . import lineage
else:
    import lineage
from pattern_lab.playground import create, room, WIDTH
from pattern_lab.return_probe import location


def audit(events, world, inherited_steps=0):
    items = world['items'].copy()
    seen = {}
    active = None
    counts = defaultdict(Counter)
    ages = defaultdict(list)
    planted = {site:plot['planted_at'] for site,plot in world.get('farm', {}).get('beds', {}).items()
               if plot['planted']}
    farming = Counter()
    step = inherited_steps
    assigned = defaultdict(Counter)
    wins = Counter()
    for e in events:
        if e.get('topic') != 'Playground':
            continue
        step += 1
        view = e['observation']
        pos = location(view['sensors'])
        fields = dict(s.split('/',1) for s in view['symbols'] if '/' in s)
        here = fields.get('here')
        if here and here != 'empty':
            seen[here, pos] = step
        action = e['action']
        effect = e.get('effect')
        if e.get('success') is not None:
            wins['ended'] += 1
            wins['completed'] += int(e['success'])
        if 'assigned_case' in e:
            if e.get('success') is not None:
                record = assigned[fields['wanted']]
                record['assigned'] += 1
                record['success'] += int(e['success'])
            continue
        if active:
            target, group, key, age = active
            end = pos
            if effect and effect[0] == 'position':
                end = effect[1]+WIDTH*effect[2]
            group['entered'] |= any(room(t) == room(target) for t in (pos,end))
            group['reached'] |= target in (pos,end)
            if e.get('success') is not None:
                if age is not None:
                    ages[key].append(age)
                counts[key].update({k:int(v) for k,v in group.items()})
                counts[key]['delivered'] += int(e['success'])
                counts[key]['wrong'] += int(not e['success'] and action=='trade')
                counts[key]['expired'] += int(not e['success'] and action!='trade')
                active = None
        if not effect:
            continue
        if effect[0] == 'holding':
            items.pop(effect[1])
        elif effect[0] == 'placed':
            items[effect[1]] = effect[2]
            seen[effect[1], effect[2]] = step
        elif effect[0] == 'requested':
            item = effect[2]
            target = items[item]
            key = 'underfoot' if target == pos else 'near' if room(target)==room(pos) else 'far'
            group = dict(requests=1, entered=room(pos)==room(target), reached=pos==target,
                         known=(item,target) in seen)
            age = step-seen[item,target] if group['known'] else None
            active = target, group, key, age
        elif effect[0] == 'plot':
            site = str(pos) if len(effect)==4 else effect[1]
            if action == 'plant':
                planted[site] = step
                farming['plantings'] += 1
            if action == 'harvest':
                age = step-planted.pop(site)
                ripe = effect[-1] > 0
                predicted = e['forecast'].get('expected')
                farming['harvests'] += 1
                farming['ripe'] += int(ripe)
                farming['next_choice'] += int(age == 1)
                farming['stage_'+fields['stage']] += 1
                if predicted and predicted[0]=='plot' and predicted[-1] is not None:
                    farming['yield_estimates'] += 1
                    farming['predicted_ripe'] += int(predicted[-1]>0)
                    farming['correct_ripe'] += int(ripe and predicted[-1]>0)
    for key, values in ages.items():
        counts[key]['median_age'] = median(values)
    return dict(choices=step-inherited_steps, deliveries=wins, requests_started_and_ended=counts,
                pending=int(active is not None), farm=farming, assigned_by_item=assigned)


def inspect_run(name):
    manifest = lineage.verify(name)
    state = lineage.inspect(lineage.VAULT/name/'current.kev')
    parent = create()
    if manifest['lineage']:
        source = manifest['lineage'][-1]
        previous = lineage.verify(source['parent'])
        if previous['sha256']['current.kev'] != source['digest']:
            raise ValueError('Parent mismatch')
        parent = lineage.inspect(lineage.VAULT/source['parent']/'current.kev').get('playground', parent)
    with (lineage.VAULT/name/'actions.jsonl').open() as events:
        result = audit(map(json.loads, events), parent, parent['steps'])
    world = state['playground']
    if result['choices'] != world['steps'] - parent['steps']:
        raise ValueError('Not a single uninterrupted segment')
    if 'farm' in world:
        for key in ('harvests','failures'):
            n = result['farm']['harvests'] - (result['farm']['ripe'] if key == 'failures' else 0)
            if n != world['farm'][key]-parent.get('farm',{}).get(key,0):
                raise ValueError('Farm counters disagree with the journal')
    return dict(checkpoint=name, steps=world['steps'], **result)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('checkpoints', nargs='+', type=lineage.label)
    print(json.dumps([inspect_run(name) for name in parser.parse_args().checkpoints], indent=2))
