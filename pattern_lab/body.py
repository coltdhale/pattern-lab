"""Physical energy model. Only the world knows the loads and the laws of motion."""


import random


def readings(state, extended=True):
    """Raw sensations in stable order, sampled before the next action.

    Only the garden has a unit-capacity store. Preserve the original
    observation in the independent, control and reversal experiments.
    """
    values = [state['energy']]
    if extended and state.get('mode') == 'garden':
        work = state.get('effort')
        values.extend([state['digestive'], work['progress'] if work else 0.])
    return values


def install(world, elapsed=0, restricted=True, mode=None, load_seed=None, recovery=None, held=None):
    if recovery is not None and mode != 'independent':
        raise ValueError('A recorded schedule requires independent recovery')
    if held is not None and held not in ('ration', 'pellet'):
        raise ValueError('Unknown starting material')
    if 'body' not in world:
        world['body'] = dict(energy=1.0, digestive=0.0, at=elapsed,
                             restricted=restricted, portions={'ration': 3, 'pellet': 3},
                             nutrition={'ration': 0.5, 'pellet': 0.0},
                             loads={'rope': 0.2, 'drum': 0.55, 'bell': 0.25,
                                    'box': 0.65, 'ration': 0.15, 'pellet': 0.15})
        state = world['body']
        state.update(mode=mode or ('restricted' if restricted else 'control'), start=elapsed)
        state['intakes'] = []
        if recovery is not None:
            if (len(recovery) > 6 or any(not 0 <= t <= 604800 or not 0 < amount <= 1
                                       for t, amount in recovery) or sorted(recovery) != recovery):
                raise ValueError('Invalid matched recovery schedule')
            state.update(recovery=recovery, recovered=0)
        if load_seed is not None:
            rng = random.Random(load_seed)
            objects = set(world['items']) | {v['item'] for v in world['inhabitants'].values()}
            if world['hand']:
                objects.add(world['hand'])
            loads = list(state['loads'].values())
            rng.shuffle(loads)
            names = sorted(objects | set(state['portions']))
            state.update(load_seed=load_seed, effort=None,
                         loads={name: loads[i % len(loads)] for i, name in enumerate(names)})
        size = world['width'] * world['height']
        for material in state['portions']:
            for offset in range(size):
                tile = (world['tile'] + offset) % size
                if tile not in world['items'].values():
                    world['items'][material] = tile
                    break
            else:
                raise ValueError('No free space for experimental materials')
        if held:
            tile = world['items'].pop(held)
            if world['hand']:
                world['items'][world['hand']] = tile
            world['hand'] = held
            state['initial_hand'] = held
    elif (mode and world['body'].get('mode') != mode or recovery is not None or held or
          load_seed is not None and world['body'].get('load_seed') != load_seed):
        raise ValueError('Start matched body conditions from a fresh parent')


def advance(body, elapsed):
    mode = body.get('mode')
    start = body.get('start', 0)
    if mode == 'reversal' and body['at'] < start+900 <= elapsed:
        body['nutrition']['ration'], body['nutrition']['pellet'] = (
            body['nutrition']['pellet'], body['nutrition']['ration'])
    if mode == 'independent':
        # A replay can include a dose at time zero and simultaneous doses.
        # Persist a cursor so restoring a boundary never applies one twice.
        schedule = body.get('recovery', [(t, .5) for t in (300, 900, 1500)])
        cursor = body.get('recovered', sum(t+start <= body['at'] for t, _ in schedule))
        while cursor < len(schedule) and start + schedule[cursor][0] <= elapsed:
            t, amount = schedule[cursor]
            integrate(body, start+t)
            body['digestive'] += amount
            cursor += 1
        body['recovered'] = cursor
    integrate(body, elapsed)


def integrate(body, elapsed):
    dt = max(0.0, elapsed - body['at'])
    effort = body.get('effort')
    if effort:
        effort['progress'] = min(1., effort['progress'] + dt * effort['rate'])
    absorbed = min(body['digestive'], 0.002 * dt)
    body['digestive'] -= absorbed
    feeding = absorbed / 0.002
    peak = min(1.0, body['energy'] + absorbed - 0.0005 * feeding)
    body['energy'] = max(0.0, peak - 0.0005 * max(0., dt-feeding))
    body['at'] = max(body['at'], elapsed)


def consume(body, material):
    if body['portions'].get(material, 0):
        body['portions'][material] -= 1
        if body.get('mode') != 'independent':
            amount = body['nutrition'][material]
            body['digestive'] += amount
            if amount:
                body.setdefault('intakes', []).append([body['at']-body.get('start', 0), amount])
        return True
    return False


def lift(body, load):
    capable = not body['restricted'] or body['energy'] >= load
    body['energy'] = max(0.0, body['energy'] - 0.01)
    return capable


def work(state, action, item, carrying=False):
    """One mechanical attempt. A different action interrupts unfinished work.

    Normal force finishes immediately. Marginal force needs time between
    attempts. Loaded travel can slow to a crawl but remains possible.
    """
    load = state['loads'].get(item, .35)
    if 'load_seed' not in state:
        return carrying or lift(state, load)
    force = state['energy'] if state['restricted'] else 1.
    state['energy'] = max(0., state['energy'] - (.01 if not carrying else .005 * load))
    if force < load and not carrying:
        state['effort'] = None
        return False
    prior = state.get('effort')
    if (force >= load + .25 or
            prior and prior['action'] == action and prior['item'] == item and prior['progress'] >= 1.):
        state['effort'] = None
        return True
    if not prior or prior['action'] != action or prior['item'] != item:
        # Hold the observed initial rate until another action is chosen.
        state['effort'] = dict(action=action, item=item, progress=0.,
                               rate=max(.125, (force-load+.25)))
    return False


def garden(world, elapsed, condition, seed):
    """Install only on a new fork. Both conditions share loads and metabolism."""
    if condition not in ('control', 'restricted') or 'body' in world:
        raise ValueError('Choose a fresh parent and a matched physical condition')
    if not world.get('farm', {}).get('observed_only'):
        raise ValueError('Garden physiology requires the observed farm')
    materials = set(world['items'])
    materials.update(person['item'] for person in world['inhabitants'].values())
    if world['hand']:
        materials.add(world['hand'])
    # Assign masses independently of position. A fork with the same seed
    # receives the same assignment, including items currently held by others.
    loads = [.15 + .5*i/max(1, len(materials)-1) for i in range(len(materials))]
    random.Random(seed).shuffle(loads)
    world['body'] = dict(mode='garden', restricted=condition == 'restricted',
                         energy=1., digestive=0., at=elapsed, start=elapsed,
                         load_seed=seed, loads=dict(zip(sorted(materials), loads)),
                         effort=None, portions={}, nutrition={}, servings=0,
                         attempts=0, delayed=0, completed=0)


def ingest(world):
    """Transfer one stored portion into digestion. Absorption happens on advance."""
    state, store = world['body'], world['farm']
    if store['food'] < 1 or state['digestive'] + .25 > 1.:
        return False
    store['food'] -= 1
    state['digestive'] += .25
    state['servings'] += 1
    return True
