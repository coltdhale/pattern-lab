"""Accelerated supervisor for a disposable, offline container. Never use a live volume."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import shutil
import sys
from pathlib import Path

from pattern_lab import resident
from pattern_lab.isolation import send_length
from pattern_lab.return_probe import ReturnProbes


def collect_lessons(options):
    """One sandbox at a time. Nothing from the donor's world is handed to KEV."""
    deliveries = []
    for i, teacher in enumerate(options.teacher):
        path = Path('/teachers') / f'{i}.kev'
        with path.open('rb') as file:
            digest = sha256()
            while block := file.read(1024*1024):
                digest.update(block)
            if digest.hexdigest() != teacher['digest']:
                raise ValueError('Teacher checkpoint changed while staging')
            file.seek(0)
            state, image = resident.read_checkpoint(file)
        donor = resident.Worker(image, state.get('variant','reference'),
                                discover='discovery' in state, mixture='shadow')
        del image
        try:
            packet = donor.call('teach', ident=teacher['ident'], method=options.teaching,
                                limit=options.skills)
            if not packet.get('records'):
                raise ValueError('No compatible portable specialists in ' + teacher['name'])
            deliveries.append((teacher, packet))
        finally:
            donor.close()
    return deliveries


class TrialWorker(resident.Worker):
    def __init__(self, snapshot, variant='reference', **flags):
        super().__init__(snapshot, variant, **flags)
        try:
            for teacher, packet in deliveries:
                record = self.call('learn', packet=packet, origin=teacher['digest'])
                transfers.append(dict(teacher, method=options.teaching, **record))
            for enabled, ids in ((False, options.unplug), (True, options.plug)):
                for ident in ids:
                    self.call('specialist', ident=ident, enabled=enabled)
        except BaseException:
            self.close()
            raise
        if options.history:
            # Recreate only observations actually presented in the parent journal.
            # The confined learner never receives the journal path or evaluator state.
            try:
                previous = {}
                with Path('/history/actions.jsonl').open() as source:
                    for line in source:
                        event = json.loads(line)
                        observation = event.get('observation')
                        if not observation or 'id' not in event:
                            continue
                        stream = observation.get('stream')
                        if not observation.get('symbols'):
                            previous.pop(stream, None)
                            continue
                        symbols = observation['symbols']
                        if omitted and omitted in symbols:
                            symbols = [s for s in symbols if s != omitted]
                            masks['observations'] += 1
                        data = dict(id=event['id'], observation=dict(
                            stream=observation.get('stream'), symbols=symbols,
                            actions=observation.get('actions'), reset_context=observation.get('reset_context'),
                            sensors=observation.get('sensors')), stamp=event['timing']['active'])
                        if not observation.get('reset_context') and stream in previous:
                            data['previous'] = previous[stream]
                        self.call('remember', record=data)
                        previous[stream] = [event['id'], event['action']]
            except BaseException:
                self.close()
                raise

    def call(self, op, **parameters):
        if op == 'observe':
            # Supply paired runs the same simulated UTC origin. Keep the
            # supervisor's wall timestamps for checkpoint and journal ordering.
            t = parameters['stamp'][0]
            parameters['stamp'] = [t, origin+t]
        return super().call(op, **parameters)


class Trial(resident.Residence):
    def run(self):
        if options.physics:
            from pattern_lab import body
            mode = options.physics
            body.install(self.state['playground'], self.active() - self.state['playground']['epoch'],
                         restricted=mode!='control', mode=mode,
                         held=options.hold_material, load_seed=options.load_seed, recovery=options.recovery)
        if options.farm:
            self.state['with_farm'] = True
            world = self.state['playground']
            if 'farm' not in world:
                # Matched environment change. No action has been selected.
                world.update(tile=9, trail=[9])
                if 9 not in world['visited']:
                    world['visited'].append(9)
        scene = self.state['playground']
        if options.observed_farm or ('body' in scene and self.state.get('with_farm')):
            if 'farm' in scene and not scene['farm'].get('observed_only'):
                raise ValueError('Use a fresh parent for sensor-only farm trials')
            resident.farm.install(scene, self.active()-scene['epoch'])
            scene['farm']['observed_only'] = True
        super().run()

    def active(self):
        return self.offset

    def wait(self, delay):
        amount = max(0, delay)
        if deadline is not None:
            amount = min(amount, max(0, deadline-self.offset))
        self.offset += amount
        if deadline is not None and self.offset >= deadline:
            self.stopping = True

    def observe(self, topic, inputs, describe, evaluate=None):
        if probes and topic == 'Playground' and not probes.step:
            inputs = dict(inputs, reset_context=True)
        if topic == 'Playground' and self.state['playground'].get('body'):
            world = self.state['playground']
            physical = world['body']
            material = world['hand'] or resident.Playground(world).at_hand()
            # Observer-only denominators. The worker sees its ordinary menu.
            self.opportunity = dict(
                elapsed=physical['at']-physical['start'],
                early=physical['energy'] >= max(physical['loads'].values()),
                available=('consume' in inputs['actions'] and len(inputs['actions']) > 1 and
                           physical['portions'].get(material, 0) > 0),
                effective=physical['nutrition'].get(material, 0) > 0)
        return super().observe(topic, inputs, describe, evaluate)

    def report(self, event, inputs):
        if event['topic'] == 'Playground' and self.state['playground'].get('body'):
            physical = self.state['playground']['body']
            event['physics'] = dict(self.opportunity, pending=bool(physical.get('effort')))
        if not sampled:
            return super().report(event, inputs)
        if probes and event['topic'] == 'Playground':
            event['assigned_case'] = len(probes.results)
            probes.record(self.state['playground'], event, inputs)
        resident.journal(dict(event, observation=inputs))
        self.state['recent'] = (self.state['recent'] + [event])[-36:]

    def save(self):
        if sampled:
            # Disposable jobs have no live viewer. Sample graph and compact
            # periodically, always capturing the final learner and its graph.
            if not self.stopping and self.state['playground']['steps'] % 120:
                return
            self.refresh_graph()
        super().save()

    def explore(self, world):
        if probes and probes.current is None:
            self.offset = probes.begin(world, self.active())
        super().explore(world)
        if world.s.get('body'):
            # Include the last interval in the checkpoint even if no further
            # decision is due. This also advances a saved unfinished attempt.
            world.advance(self.active() - world.s['epoch'])
        if probes and len(probes.results) == len(probes.cases):
            self.stopping = True
        if world.s['steps'] >= limit:
            self.stopping = True


def summarize():
    state = json.loads((resident.FEED/'live.json').read_text())
    actions, counts, tasks = Counter(), Counter(), Counter()
    effects, passages, locations = set(), set(), set()
    body_counts = Counter()
    periods = [Counter(), Counter()]
    with (resident.HOME/'actions.jsonl').open() as events:
        for line in events:
            event = json.loads(line)
            if event['topic'] == 'Library':
                counts['reads'] += 1
                passages.add(event['input'])
            elif event['topic'] == 'Playground':
                actions[event['action']] += 1
                if 'opportunity' in event:
                    counts['opportunities'] += 1
                    counts['explored'] += int(event['opportunity']['followed'])
                if event.get('route',{}).get('contrast'):
                    counts['contrast_proposals'] += 1
                if state['playground'].get('body'):
                    energy = event['observation']['sensors'][-1]
                    diagnostic = event['physics']
                    phase = periods[int(diagnostic['elapsed'] >= 900)]
                    phase['choices'] += 1
                    phase['pending'] += int(diagnostic['pending'])
                    if diagnostic['available']:
                        phase['available'] += 1
                        if diagnostic['early']:
                            phase['early_available'] += 1
                            phase['early_intakes'] += int(event['action'] == 'consume')
                        if event['action'] == 'consume':
                            phase['intakes'] += 1
                            phase['nutritious_intakes'] += int(diagnostic['effective'])
                    if event['action'] == 'take':
                        phase['attempts'] += 1
                        phase['lifted'] += int(event['effect'] is not None)
                        body_counts['lift_attempts'] += 1
                        body_counts['failed_lifts'] += int(event['effect'] is None and not diagnostic['pending'])
                    if event['action'] == 'consume':
                        body_counts['consumption_attempts'] += 1
                        body_counts['successful_consumptions'] += int(event['effect'] is not None)
                        body_counts['consumptions_below_half_energy'] += int(event['effect'] is not None and energy < .5)
                locations.add(tuple(event['observation']['sensors'][:2]))
                if event['effect']:
                    effects.add(tuple(event['effect']))
                counts['new_effects'] += int(event['encounters'] == 1)
                counts['skill_uses'] += int(event.get('skill') is not None)
                f = event['forecast']
                if event['action'] == 'harvest' and 'anticipation' in event:
                    prior = event['anticipation']
                    if prior['expected'] != f['expected'] or prior['known'] != (f['correct'] is not None):
                        raise ValueError('Effect estimate changed after action')
                    expected = prior['expected']
                    actual = event['effect']
                    if prior['known'] and expected and expected[0]=='plot' and expected[-1] is not None:
                        counts['yield_predictions'] += 1
                        counts['yield_matches'] += int(expected[-1] == actual[-1])
                        counts['predicted_ripe'] += int(expected[-1]>0)
                        counts['predicted_and_ripe'] += int(expected[-1]>0 and actual[-1]>0)
                    else:
                        counts['yield_unknown'] += 1
                if f['correct'] is not None:
                    counts['predictions'] += 1
                    counts['matches'] += int(f['correct'])
                if 'comparison' in f:
                    for key, value in f['comparison'].items():
                        counts[key] += int(value)
                if event.get('goal'):
                    counts['task_steps'] += 1
                    route = event.get('route')
                    if route:
                        counts['route_proposals'] += int(bool(route['first']))
                        counts['route_agreements'] += int(route['followed'])
                        counts['route_reused'] += int(route['continued'])
                        counts['route_masked'] += int(route['masked'])
                if event.get('success') is not None:
                    counts['deliveries'] += 1
                    counts['correct_deliveries'] += int(event['success'])
            elif event.get('success') is not None:
                tasks[event['topic']] += 1
                tasks[event['topic']+'_correct'] += int(event['success'])
    observed = sum(actions.values())
    at_horizon = deadline is not None and state['active'] >= deadline-1e-6
    if state['status'] != 'stopped' or observed > steps or (not probes and not at_horizon and observed != steps):
        raise RuntimeError('Trial interrupted')
    farm = state['playground'].get('farm')
    production = {k:farm[k] for k in ('food','harvests','failures','returned')} if farm else None
    # Actions and outcomes cover this segment. Expose the delta separately
    # so summing successive segments never counts a previous harvest twice.
    prior = initial['playground'].get('farm', {})
    change = {k:v-prior.get(k,0) for k,v in production.items()} if production else None
    if change and change['harvests'] != actions['harvest']:
        raise RuntimeError('Farm counter does not match journal')
    if state['playground'].get('body'):
        elapsed = state['active']-initial['active']
        lifted = sum(phase['lifted'] for phase in periods)
        body_counts = dict(body_counts, completed_lifts=lifted, lifts_per_hour=3600*lifted/elapsed,
                           before_900=periods[0], after_900=periods[1])
    provenance = dict(image=options.image_id, supervisor=sha256(Path(__file__).read_bytes()).hexdigest(),
                      parent=options.digest, history=options.history, sampled=sampled)
    return dict(provenance=provenance, observed_farm=bool(farm and farm.get('observed_only')),
                specialists=state.get('specialists'), teachers=transfers,
                unplugged=options.unplug, plugged=options.plug,
                farm=production, farm_delta=change, body=state['playground'].get('body'),
                body_outcomes=body_counts, source=options.name, variant=variant,
                start=limit-steps, choices=observed, virtual_waits=True,
                stop_reason='assigned requests' if probes else 'time limit' if at_horizon else 'choice limit',
                simulated_seconds=state['active']-initial['active'],
                actions=actions, outcomes=counts, practice=tasks, distinct_passages=len(passages),
                locations=len(locations), effects=len(effects), definitions=state['network']['total'],
                pathways=state['network']['counts'].get('Pathway',0),
                evaluated=state['network']['evaluated'], controller=state['playground'].get('controller'),
                bytes=state['count']['bytes'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('name')
    parser.add_argument('digest')
    parser.add_argument('steps', type=int)
    parser.add_argument('variant')
    parser.add_argument('--image-id')
    parser.add_argument('--export', action='store_true')
    parser.add_argument('--history', action='store_true')
    parser.add_argument('--farm', action='store_true')
    parser.add_argument('--observed-farm', action='store_true')
    parser.add_argument('--physics', choices=['restricted','control','independent','reversal'])
    parser.add_argument('--hold-material', choices=['ration','pellet'])
    parser.add_argument('--load-seed', type=int)
    parser.add_argument('--recovery', type=json.loads)
    parser.add_argument('--probes', type=int)
    parser.add_argument('--seed', type=int, default=0)
    parser.add_argument('--omit-history-symbol')
    parser.add_argument('--seconds', type=float)
    parser.add_argument('--sampled', action='store_true')
    parser.add_argument('--teacher', action='append', type=json.loads, default=[])
    parser.add_argument('--skills', type=int, default=16)
    parser.add_argument('--teaching', choices=['skill','lesson','both'], default='both')
    parser.add_argument('--unplug', action='append', type=int, default=[])
    parser.add_argument('--plug', action='append', type=int, default=[])
    options = parser.parse_args()
    steps, variant = options.steps, options.variant
    if not 1 <= steps <= 10000:
        raise ValueError('Expected 1–10000 additional choices')
    args = {} if variant == 'reference' else {'variant': variant}
    resident.fork(sys.stdin.buffer, options.name, options.digest, **args)
    with (resident.HOME/'current.kev').open('rb') as checkpoint:
        initial = resident.read_metadata(checkpoint)
    if initial.get('variant','reference') != variant:
        raise ValueError('Use the checkpoint variant or start from its parent')
    limit = initial.get('playground',{}).get('steps',0) + steps
    seconds = options.seconds
    if seconds is not None and not 0 < seconds <= 604800:
        raise ValueError('Expected simulated duration within seven days')
    deadline = initial['active'] + seconds if seconds is not None else None
    origin = initial['born']
    omitted = options.omit_history_symbol
    masks = Counter()
    probes = None
    sampled = bool(options.sampled or options.probes)
    if options.probes:
        with Path('/history/actions.jsonl').open() as events:
            probes = ReturnProbes(initial['playground'], initial['active'], map(json.loads, events),
                                  options.probes, options.seed)
    transfers = []
    deliveries = collect_lessons(options)
    resident.Residence = Trial
    resident.Worker = TrialWorker
    resident.supervise()
    summary = summarize()
    if omitted:
        summary['interference'] = dict(symbol=omitted, observations=masks['observations'])
    if probes:
        summary['probes'] = probes.summary()
    if options.export:
        for name in ('current.kev','actions.jsonl'):
            path = resident.HOME/name
            send_length(sys.stdout.buffer, path.stat().st_size)
            with path.open('rb') as source:
                shutil.copyfileobj(source, sys.stdout.buffer)
    print(json.dumps(summary, indent=2))
