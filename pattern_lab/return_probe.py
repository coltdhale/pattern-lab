"""Supervisor-only matched delivery challenges. No oracle data enters the worker."""
from collections import Counter, deque
from copy import deepcopy
from hashlib import sha256
import json
import random

from .playground import DIRECTIONS, HEIGHT, WIDTH, REQUEST_MOVES, Playground, room


def location(sensors):
    return round(sensors[0] * (WIDTH - 1)) + WIDTH * round(sensors[1] * (HEIGHT - 1))


def sightings(events):
    """Use only positions actually paired with an identified local item."""
    result = {}
    step = 0
    for event in events:
        if event.get('topic') != 'Playground':
            continue
        step += 1
        view = event['observation']
        tile = location(view['sensors'])
        for symbol in view['symbols']:
            if symbol.startswith('here/') and symbol != 'here/empty':
                result[symbol[5:], tile] = (step, event['id'], event['timing']['active'])
    return {key: (step+1-n, ident, stamp) for key, (n, ident, stamp) in result.items()}


def shortest(state, start, target):
    """Minimum physical steps, including opening closed doors. Evaluator only."""
    # Door opening costs one extra action. A shortest path never needs to
    # cross the same door twice, so the search need not copy door states.
    world = Playground(dict(state, tile=start))
    queue = deque([(start, [])])
    best = {start: []}
    while queue:
        tile, path = queue.popleft()
        world.s['tile'] = tile
        for action in DIRECTIONS:
            dest, door = world.neighbor(action)
            if dest is None:
                continue
            extra = ['open '+action] if door and not door['open'] else []
            candidate = path + extra + [action]
            if dest not in best or len(candidate) < len(best[dest]):
                best[dest] = candidate
                queue.append((dest, candidate))
    return best[target]


def witness(state, elapsed):
    """Actually replay a legal solution against the moving recipient in a clone."""
    copy = deepcopy(state)
    world = Playground(copy)
    task = copy['request']
    actions = []
    while len(actions) < REQUEST_MOVES:
        world.advance(elapsed + 2 * len(actions))
        if not copy['hand']:
            path = shortest(copy, copy['tile'], copy['items'][task['item']])
            action = path[0] if path else 'take'
        elif world.company() == task['name']:
            action = 'trade'
        else:
            dest = copy['inhabitants'][task['name']]['tile']
            action = shortest(copy, copy['tile'], dest)[0]
        world.act(action)
        actions.append(action)
        if copy['delivery'] is not None:
            if copy['delivery']:
                return len(actions)
            break
    raise ValueError('Assigned challenge lacks a verified solution')


class ReturnProbes:
    """Reset only the test scene between cases. Learning continues across cases."""
    def __init__(self, world, active, events, count, seed):
        if world.get('request') or 'farm' in world or 'body' in world:
            raise ValueError('Use an ordinary checkpoint between requests')
        self.seed = seed
        self.parent = deepcopy(world)
        self.source = sightings(events)
        self.cases = []
        self.results = []
        self.current = None
        self.step = 0
        rng = random.Random(seed)
        known = [(name, item) for name in sorted(world['inhabitants'])
                 for item, pos in sorted(world['items'].items()) if (item, pos) in self.source]
        pools = {}
        for kind in ('near', 'far'):
            pairs = []
            for name, item in known:
                near = room(world['items'][item]) == room(world['inhabitants'][name]['tile'])
                if near == (kind == 'near'):
                    pairs.append((name, item))
            if not pairs:
                raise ValueError('Parent needs directly observed items both near and far')
            pools[kind] = pairs
        # Each block has five distant cases and one of each control.
        kinds = []
        for i in range(0, count, 5):
            block = ['far'] * min(5, count-i) + ['near', 'unseen']
            rng.shuffle(block)
            kinds.extend(block)
        bags = {}
        for i, kind in enumerate(kinds):
            if not bags.get(kind):
                bags[kind] = list(pools['far' if kind == 'unseen' else kind])
                rng.shuffle(bags[kind])
            name, item = bags[kind].pop()
            # Independent of how long either copy spent on previous requests.
            # Even 48 consecutive 16-move room practices fit in one slot.
            at = active + 2700*i + rng.randrange(180)
            scene = deepcopy(world)
            if scene['hand']:
                free = [t for t in range(WIDTH*HEIGHT) if t not in scene['items'].values()]
                scene['items'][scene['hand']] = rng.choice(free)
                scene['hand'] = None
            if kind == 'unseen':
                alias = f'probe{seed}x{i}'
                scene['items'][alias] = scene['items'].pop(item)
                item = alias
            for door in scene['doors']:
                door['open'] = bool(rng.getrandbits(1))
            sim = Playground(scene)
            sim.advance(at-world['epoch'])
            starts = []
            for tile in range(WIDTH*HEIGHT):
                scene['tile'] = tile
                if sim.company() == name:
                    starts.append(tile)
            scene['tile'] = rng.choice(starts)
            scene['request'] = dict(item=item, name=name, due=scene['steps'] + REQUEST_MOVES)
            length = witness(scene, at-world['epoch'])
            target = scene['items'][item]
            self.cases.append(dict(kind=kind, at=at, name=name, item=item, target=target,
                                   start=scene['tile'], items=scene['items'], doors=scene['doors'],
                                   feasible_steps=length))
        self.digest = sha256(json.dumps(self.cases, sort_keys=True).encode()).hexdigest()

    def begin(self, world, active):
        case = self.cases[len(self.results)]
        if active > case['at']:
            raise RuntimeError('Probe timing slot exceeded')
        self.current = case
        self.step = 0
        s = world.s
        s.update(items=case['items'].copy(), tile=case['start'], hand=None, trail=[case['start']],
                 inhabitants=deepcopy(self.parent['inhabitants']), doors=deepcopy(case['doors']),
                 request=dict(name=case['name'], item=case['item'], due=s['steps'] + REQUEST_MOVES))
        world.advance(case['at'] - s['epoch'])
        sighting = self.source.get((case['item'], case['target']))
        self.row = dict(kind=case['kind'], feasible_steps=case['feasible_steps'],
                        parent_age=sighting[0] if sighting else None,
                        parent_seconds=round(case['at']-sighting[2], 2) if sighting else None,
                        distance=len(shortest(s, s['tile'], case['target'])),
                        room=room(case['target']), recalled=False, stale=False,
                        route_to_item=False, followed_to_item=False, reached_room=False,
                        reached_item=False, acquired=False, returned=False)
        return case['at']

    def record(self, state, event, view):
        """Evaluate the pre-action trace against private truth after the action."""
        self.step += 1
        case, row = self.current, self.row
        target, item = case['target'], case['item']
        before = location(view['sensors'])
        after = state['tile']
        route = event.get('route') or {}
        relevant = [r for r in event.get('recall', []) if 'here/'+item in r['symbols']
                    and r.get('stream') == 'playground' and len(r.get('sensors') or []) >= 2]
        correct = [r for r in relevant if location(r['sensors']) == target]
        destination = route.get('destination')
        if self.step == 1:
            row.update(first=event['action'], first_recall=bool(correct),
                       first_proposal=route.get('first'), first_evidence=route.get('evidence'),
                       first_to_item=bool(destination and location(destination) == target),
                       first_progress=len(shortest(state, after, target)) < row['distance'])
        if not row['reached_item'] and before != target:
            row['recalled'] |= bool(correct)
            row['stale'] |= len(correct) < len(relevant)
            if destination and location(destination) == target:
                row['route_to_item'] = True
                row['followed_to_item'] |= bool(route.get('followed'))
        row['reached_room'] |= room(before) == room(target) or room(after) == room(target)
        row['reached_item'] |= target in (before, after)
        row['acquired'] |= state['hand'] == item
        row['returned'] |= 'near/'+case['name'] in view['symbols'] and 'hand/'+item in view['symbols']
        if event['success'] is not None:
            row.update(steps=self.step, success=event['success'],
                       wrong_exchange=not event['success'] and event['action'] == 'trade')
            self.results.append(row)
            self.current = None

    def summary(self):
        if len(self.results) != len(self.cases):
            raise ValueError('Incomplete assigned probe run')
        totals = {}
        for row in self.results:
            counts = totals.setdefault(row['kind'], Counter())
            counts['assigned'] += 1
            for key, value in row.items():
                if isinstance(value, bool):
                    counts[key] += int(value)
        return dict(seed=self.seed, schedule=self.digest, deadline=REQUEST_MOVES,
                    totals=totals, cases=self.results)
