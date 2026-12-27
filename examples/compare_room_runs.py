"""Compare two saved classic suite traces without running or training KEV.

python -m examples.compare_room_runs before.jsonl after.jsonl --episodes 3000
"""
import argparse
from collections import Counter
from itertools import islice, zip_longest
import json


ROOMS = ('Choice', 'Hidden cue', 'Navigation', 'Reversal', 'Recovery')
BLOCK = 12


def opening(row):
    step = row['steps'][0]
    return (row['number'], row['challenge'], row['width'], row['target'], row['image'],
            row['actions'], step['before'], step['cue'])


def record(summary, row):
    steps = row['steps']
    end = steps[-1]
    summary['attempts'] += 1
    summary['steps'] += len(steps)
    if row['success']:
        summary['wins'] += 1
        summary['steps_on_wins'] += len(steps)
    elif row['challenge'] in ROOMS[2:]:
        if end['action'] != 'touch':
            summary['timeouts'] += 1
        elif 0 < end['before'] < row['width'] - 1:
            summary['interior_selections'] += 1
        else:
            summary['wrong_endpoint'] += 1


def compare(before, after, episodes=None):
    """Require matching starts and order. Pair at episode level, never by action."""
    entries = zip_longest(before, after)
    if episodes is not None:
        if episodes <= 0:
            raise ValueError('Expected a positive episode count')
        entries = islice(entries, episodes)
    totals = {}
    passed = Counter()
    block = Counter()
    rotation = Counter()
    n = 0
    for n, lines in enumerate(entries, 1):
        if None in lines:
            raise ValueError('Different trace lengths. Select a shared prefix with --episodes')
        left, right = map(json.loads, lines)
        name = ROOMS[((n - 1) // BLOCK) % len(ROOMS)]
        if (left['number'] != n or left['challenge'] != name or left['width'] != 5
                or opening(left) != opening(right)):
            raise ValueError(f'Incompatible classic suite openings at episode {n}')
        if name not in totals:
            totals[name] = {key: Counter(attempts=0, wins=0, steps=0, steps_on_wins=0,
                                         interior_selections=0, timeouts=0, wrong_endpoint=0)
                            for key in ('before', 'after')}
        for key, row in [('before', left), ('after', right)]:
            record(totals[name][key], row)
            block[key] += int(row['success'])
            if n % BLOCK == 0:
                rotation[key] += int(block[key] >= 10)
                block[key] = 0
            if n % (len(ROOMS) * BLOCK) == 0:
                passed[key] += int(rotation[key] == len(ROOMS))
                rotation[key] = 0
    if not n or (episodes is not None and n < episodes):
        raise ValueError('Insufficient paired episodes')
    return dict(episodes=n, rotations=n // (len(ROOMS) * BLOCK),
                rotations_passed=dict(before=passed['before'], after=passed['after']),
                rooms=totals)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('before', type=argparse.FileType('r', encoding='utf-8'))
    parser.add_argument('after', type=argparse.FileType('r', encoding='utf-8'))
    parser.add_argument('--episodes', type=int)
    args = parser.parse_args()
    with args.before, args.after:
        print(json.dumps(compare(args.before, args.after, args.episodes), indent=2))
