"""Accelerated supervisor for a disposable, offline container. Never use a live volume."""
from collections import Counter
import json
import shutil
import struct
import sys
from pathlib import Path

from pattern_lab import resident
from pattern_lab.return_probe import ReturnProbes


class TrialWorker(resident.Worker):
    def __init__(self, snapshot, variant='reference'):
        super().__init__(snapshot, variant)
        if variant in ('recall','prospective','intent','masked','relational','withheld') and '--history' in sys.argv[5:]:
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
                        data = dict(id=event['id'], observation=dict(
                            stream=observation.get('stream'), symbols=observation['symbols'],
                            actions=observation.get('actions'),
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
        if '--physics' in sys.argv[5:]:
            from pattern_lab import body
            mode = sys.argv[sys.argv.index('--physics')+1]
            body.install(self.state['playground'], self.active() - self.state['playground']['epoch'],
                         restricted=mode!='control', mode=mode)
        if '--farm' in sys.argv[5:]:
            self.state['with_farm'] = True
            world = self.state['playground']
            if 'farm' not in world:
                # Matched environment change. No action has been selected.
                world.update(tile=9, trail=[9])
                if 9 not in world['visited']:
                    world['visited'].append(9)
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
        return super().observe(topic, inputs, describe, evaluate)

    def report(self, event, inputs):
        if not probes:
            return super().report(event, inputs)
        if event['topic'] == 'Playground':
            event['assigned_case'] = len(probes.results)
            probes.record(self.state['playground'], event, inputs)
        resident.journal(dict(event, observation=inputs))
        self.state['recent'] = (self.state['recent'] + [event])[-36:]

    def save(self):
        if probes:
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
        if probes and len(probes.results) == len(probes.cases):
            self.stopping = True
        if world.s['steps'] >= limit:
            self.stopping = True


def summarize():
    state = json.loads((resident.FEED/'live.json').read_text())
    actions, counts, tasks = Counter(), Counter(), Counter()
    effects, passages, locations = set(), set(), set()
    body_counts = Counter()
    with (resident.HOME/'actions.jsonl').open() as events:
        for line in events:
            event = json.loads(line)
            if event['topic'] == 'Library':
                counts['reads'] += 1
                passages.add(event['input'])
            elif event['topic'] == 'Playground':
                actions[event['action']] += 1
                if state['playground'].get('body'):
                    energy = event['observation']['sensors'][-1]
                    if event['action'] == 'take':
                        body_counts['lift_attempts'] += 1
                        body_counts['failed_lifts'] += int(event['effect'] is None)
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
    if state['status'] != 'stopped' or observed > steps or (not probes and deadline is None and observed != steps):
        raise RuntimeError('Trial interrupted')
    farm = state['playground'].get('farm')
    production = {k:farm[k] for k in ('food','harvests','failures','returned')} if farm else None
    # Actions and outcomes cover this segment. Expose the delta separately
    # so summing successive segments never counts a previous harvest twice.
    prior = initial['playground'].get('farm', {})
    change = {k:v-prior.get(k,0) for k,v in production.items()} if production else None
    if change and change['harvests'] != actions['harvest']:
        raise RuntimeError('Farm counter does not match journal')
    return dict(farm=production, farm_delta=change, body=state['playground'].get('body'), body_outcomes=body_counts, source=sys.argv[1], variant=variant, start=limit-steps, choices=observed, virtual_waits=True,
                stop_reason='assigned requests' if probes else 'time limit' if deadline is not None and state['active'] >= deadline-1e-6 else 'choice limit',
                simulated_seconds=state['active']-initial['active'],
                actions=actions, outcomes=counts, practice=tasks, distinct_passages=len(passages),
                locations=len(locations), effects=len(effects), definitions=state['network']['total'],
                pathways=state['network']['counts'].get('Pathway',0),
                evaluated=state['network']['evaluated'], controller=state['playground'].get('controller'),
                bytes=state['count']['bytes'])


if __name__ == '__main__':
    steps = int(sys.argv[3])
    variant = sys.argv[4]
    if not 1 <= steps <= 10000:
        raise ValueError('Expected 1–10000 additional choices')
    args = {} if variant == 'reference' else {'variant': variant}
    resident.fork(sys.stdin.buffer, sys.argv[1], sys.argv[2], **args)
    initial = resident.restore()[0]
    if initial.get('variant','reference') != variant:
        raise ValueError('Use the checkpoint variant or start from its parent')
    limit = initial.get('playground',{}).get('steps',0) + steps
    seconds = float(sys.argv[sys.argv.index('--seconds')+1]) if '--seconds' in sys.argv[5:] else None
    if seconds is not None and not 0 < seconds <= 604800:
        raise ValueError('Expected simulated duration within seven days')
    deadline = initial['active'] + seconds if seconds is not None else None
    origin = initial['born']
    probes = None
    if '--probes' in sys.argv[5:]:
        with Path('/history/actions.jsonl').open() as events:
            probes = ReturnProbes(initial['playground'], initial['active'], map(json.loads, events),
                                  int(sys.argv[sys.argv.index('--probes')+1]),
                                  int(sys.argv[sys.argv.index('--seed')+1]))
    resident.Residence = Trial
    resident.Worker = TrialWorker
    resident.supervise()
    summary = summarize()
    if probes:
        summary['probes'] = probes.summary()
    if '--export' in sys.argv[5:]:
        for name in ('current.kev','actions.jsonl'):
            path = resident.HOME/name
            sys.stdout.buffer.write(struct.pack('!I', path.stat().st_size))
            with path.open('rb') as source:
                shutil.copyfileobj(source, sys.stdout.buffer)
    print(json.dumps(summary, indent=2))
