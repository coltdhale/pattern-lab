"""Supervisor-only measurements. Nothing here participates in action selection."""
from hashlib import sha256
import json

from .playground import DIRECTIONS, room


def meter(state):
    return state.setdefault('learning', dict(start=state['events'], decisions=0, families={},
                                            observe_ms=0., replay_ms=0., replay_calls=0,
                                            ripe_choices=0, ripe_harvests=0, produce=0))


def replay_cost(state, elapsed):
    metrics = meter(state)
    metrics['replay_calls'] += 1
    metrics['replay_ms'] += elapsed * 1000


def grade(metrics, family, success, context, moves):
    group = metrics['families'].setdefault(family, dict(
        wins=0, trials=0, moves=0, recent=[], first_wins=0, seen=[], peak=None,
        criterion=None, dropped=None, recoveries=0, last_recovery=None))
    group['wins'] += int(success)
    group['trials'] += 1
    group['moves'] += moves
    if context is not None and len(group['seen']) < 512:
        key = sha256(json.dumps(context, sort_keys=True).encode()).hexdigest()[:24]
        if key not in group['seen']:
            group['seen'].append(key)
            group['first_wins'] += int(success)
    recent = group['recent'] = (group['recent']+[int(success)])[-50:]
    if len(recent)<50:
        return
    rate = sum(recent)/50
    group['rate'] = rate
    group['peak'] = max(group['peak'] or 0., rate)
    group['retained'] = rate/group['peak'] if group['peak'] else None
    if rate>=.8:
        if group['criterion'] is None:
            group['criterion'] = dict(moves=group['moves'], trials=group['trials'],
                                      decisions=metrics['decisions'])
        elif group['dropped'] is not None:
            group['last_recovery'] = group['moves']-group['dropped']
            group['recoveries'] += 1
            group['dropped'] = None
    elif rate<.75 and group['criterion'] and group['dropped'] is None:
        group['dropped'] = group['moves']


def record(state, event, inputs, elapsed):
    metrics = meter(state)
    metrics['decisions'] += 1
    metrics['observe_ms'] += elapsed * 1000
    topic, success = event['topic'], event.get('success')
    if topic != 'Playground':
        if success is None:
            if topic in ('Lesson','Chat'):
                metrics['fact'] = event['input']
            return
        if topic == 'Room':
            scene = state['room']
            key = [scene['goal'], scene['left'], scene['path'][0]]
            moves = scene['steps']
        elif topic == 'Timing':
            key, moves = state['timing']['answer'], 2
        else:
            key, moves = [metrics.get('fact'),event['input']], 2
        grade(metrics,topic,success,key,moves)
        metrics.pop('fact', None)
        return
    world = state['playground']
    effect = event.get('effect')
    study = event.get('study')
    if study:
        audit = metrics.setdefault('self_study', dict(methods={}, objectives={}, variants=0))
        # Waiting is a real choice if alternatives exist. Reserve idle for
        # periods without any available work or a question under study.
        if study.get('activity'):
            category = study['activity']
            if category == 'exploring' and inputs['actions'] == ['wait'] and not study['eligible']:
                category = 'idle'
            activity = audit.setdefault('activity', {})
            activity[category] = activity.get(category, 0) + 1
            opportunities = audit.setdefault('opportunities', dict(
                free=0, eligible=0, reachable=0, offered=0, followed=0, reopened=0))
            if category not in ('occupied', 'idle'):
                opportunities['free'] += 1
                opportunities['eligible'] += int(study['eligible'] > 0)
                opportunities['reachable'] += int(study['reachable'] > 0)
                opportunities['offered'] += int(category in ('planning', 'investigating'))
                opportunities['followed'] += int(study['source'] == 'pursuit')
                opportunities['reopened'] += int(study['reopened'])
            event['activity'] = category
            world['activity'] = category
        status = study['status']
        audit['objectives'][status] = audit['objectives'].get(status, 0)+1
        audit['variants'] += study['variants']
        methods = audit['methods']
        methods[study['method']] = methods.get(study['method'], 0)+1
    if 'physical' in event:
        # Private measurements of attempts and later outcomes. No outcome
        # here becomes a learner input, prediction target or reward.
        physical = metrics.setdefault('physical', dict(
            opportunities=0, attempts=0, portions=0, first_intake=None,
            lifts=0, lifted=0, loaded_moves=0, moved=0,
            stalled={}, resumed=0, resumed_after_intake=0))
        if 'consume' in inputs['actions']:
            physical['opportunities'] += 1
        if event['action'] == 'consume':
            physical['attempts'] += 1
            if effect:
                physical['portions'] += 1
                if physical['first_intake'] is None:
                    physical['first_intake'] = event['number']
        if event['action'] == 'take':
            physical['lifts'] += 1
            if effect:
                physical['lifted'] += 1
                before = physical['stalled'].pop(world['hand'], None)
                if before is not None:
                    physical['resumed'] += 1
                    physical['resumed_after_intake'] += int(physical['portions'] > before)
            else:
                material = next((name for name, tile in world['items'].items()
                                 if tile == world['tile']), None)
                if material is not None:
                    physical['stalled'].setdefault(material, physical['portions'])
        if world['hand'] and event['action'] in DIRECTIONS:
            physical['loaded_moves'] += 1
            physical['moved'] += int(bool(effect))
    if inputs.get('reset_context'):
        metrics.pop('request',None)
    if effect and effect[0]=='requested':
        _, name, item = effect
        tile, dest = world['tile'], world['items'][item]
        kind = 'underfoot' if tile==dest else 'near' if room(tile)==room(dest) else 'distant'
        metrics['request'] = dict(kind=kind, key=[name,item,tile,dest], start=world['steps'],
                                  item=item, dest=dest, origin=tile, reached=tile==dest, held=False, returned=False)
    current = metrics.get('request')
    if current:
        current['reached'] |= world['tile']==current['dest']
        current['held'] |= world['hand']==current['item'] or success is True
        current['returned'] |= (world['tile']==current['origin'] and world['hand']==current['item']) or success is True
    if success is not None:
        if current:
            family = 'delivery/'+current['kind']
            grade(metrics,family,success,current['key'],world['steps']-current['start'])
            group = metrics['families'][family]
            for stage in ('reached','held','returned'):
                group[stage] = group.get(stage,0)+int(current[stage])
            del metrics['request']
        else:
            metrics['unclassified'] = metrics.get('unclassified',0)+1
    if 'stage/ripe' in inputs.get('symbols',[]) and 'harvest' in inputs['actions']:
        metrics['ripe_choices'] += 1
        metrics['ripe_harvests'] += int(event['action']=='harvest')
    if event['action']=='harvest':
        harvest = world['farm']['last']
        if study:
            # Only this evaluator knows which effect field describes yield.
            # The forecast already crossed the worker boundary before act().
            prediction = next((mean for slot, mean, _ in study['numeric'] if slot == 3), None)
            timing = 'immediate' if harvest['age'] <= 1 else 'away' if harvest['away'] else 'local'
            totals = audit.setdefault('yield', {}).setdefault(timing, dict(
                attempts=0, predicted=0, squared_error=0., produce=0, empty=0))
            totals['attempts'] += 1
            totals['produce'] += harvest['produce']
            totals['empty'] += int(harvest['produce'] == 0)
            if prediction is not None:
                totals['predicted'] += 1
                totals['squared_error'] += (prediction - harvest['produce'])**2
            event['yield_forecast'] = dict(predicted=prediction, actual=harvest['produce'],
                                           method=study['method'], timing=timing)
            world['yield_forecast'] = event['yield_forecast']
        metrics['produce'] += harvest['produce']
        grade(metrics,'harvest',harvest['produce']>0,[harvest['site'],harvest['stage']],1)


def compare(reference, candidate):
    """Descriptive gates for matched observation periods. Missing data stays unknown."""
    result = {}
    for name, group in candidate['families'].items():
        prior = reference['families'].get(name)
        if not prior:
            continue
        a,b = prior['criterion'],group['criterion']
        speed = 1-b['moves']/a['moves'] if a and b and a['moves'] else None
        delta = (group['rate']-prior['rate'] if 'rate' in group and 'rate' in prior else None)
        retained = group.get('retained')
        result[name] = dict(move_saving=speed, recent_change=delta, retained=retained,
                            faster=speed>=.25 if speed is not None else None,
                            stable=delta>=-.050000001 if delta is not None else None,
                            retention=retained>=.9 if retained is not None else None)
    return result
