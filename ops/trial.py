"""Accelerated supervisor for a disposable, offline container. Never use a live volume."""
from collections import Counter
import json
import sys

from pattern_lab import resident


class Trial(resident.Residence):
    def active(self):
        return self.offset

    def wait(self, delay):
        self.offset += max(0, delay)

    def explore(self, world):
        super().explore(world)
        if world.s['steps'] >= limit:
            self.stopping = True


def summarize():
    state = json.loads((resident.FEED/'live.json').read_text())
    actions = Counter()
    effects = set()
    passages = set()
    locations = set()
    counts = Counter()
    with (resident.HOME/'actions.jsonl').open() as events:
        for line in events:
            event = json.loads(line)
            if event['topic'] == 'Library':
                counts['reads'] += 1
                passages.add(event['input'])
            elif event['topic'] == 'Playground':
                actions[event['action']] += 1
                locations.add(tuple(event['observation']['sensors'][:2]))
                if event['effect']:
                    effects.add(tuple(event['effect']))
                if event['forecast']['correct'] is not None:
                    counts['predictions'] += 1
                    counts['matches'] += int(event['forecast']['correct'])
                if event.get('success') is not None:
                    counts['deliveries'] += 1
                    counts['correct_deliveries'] += int(event['success'])
    if state['status'] != 'stopped' or sum(actions.values()) != steps:
        raise RuntimeError('Trial interrupted')
    print(json.dumps(dict(source=sys.argv[1], start=limit-steps, choices=steps, virtual_waits=True,
                          actions=actions, outcomes=counts, distinct_passages=len(passages),
                          locations=len(locations), effects=len(effects),
                          pathways=state['network']['counts'].get('Pathway',0),
                          evaluated=state['network']['evaluated'],
                          bytes=state['count']['bytes']), indent=2))


if __name__ == '__main__':
    steps = int(sys.argv[3])
    if not 1 <= steps <= 10000:
        raise ValueError('Expected 1–10000 additional choices')
    resident.fork(sys.stdin.buffer, sys.argv[1], sys.argv[2])
    limit = resident.restore()[0].get('playground',{}).get('steps',0) + steps
    resident.Residence = Trial
    resident.supervise()
    summarize()
