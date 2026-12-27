"""Optional physical energy model for disposable playground experiments."""


def install(world, elapsed=0, restricted=True, mode=None):
    if 'body' not in world:
        world['body'] = dict(energy=1.0, digestive=0.0, at=elapsed,
                             restricted=restricted, portions={'ration': 3, 'pellet': 3},
                             nutrition={'ration': 0.5, 'pellet': 0.0},
                             loads={'rope': 0.2, 'drum': 0.55, 'bell': 0.25,
                                    'box': 0.65, 'ration': 0.15, 'pellet': 0.15})
        state = world['body']
        state.update(mode=mode or ('restricted' if restricted else 'control'), start=elapsed)
        size = world['width'] * world['height']
        for material in state['portions']:
            for offset in range(size):
                tile = (world['tile'] + offset) % size
                if tile not in world['items'].values():
                    world['items'][material] = tile
                    break
            else:
                raise ValueError('No free space for experimental materials')
    elif mode and world['body'].get('mode') != mode:
        raise ValueError('Start matched body conditions from a fresh parent')


def advance(body, elapsed):
    mode = body.get('mode')
    start = body.get('start', 0)
    if mode == 'reversal' and body['at'] < start+900 <= elapsed:
        body['nutrition']['ration'], body['nutrition']['pellet'] = (
            body['nutrition']['pellet'], body['nutrition']['ration'])
    if mode == 'independent':
        # External absorption pulses are independent of consumption.
        for time in (start+300, start+900, start+1500):
            if body['at'] < time <= elapsed:
                integrate(body, time)
                body['digestive'] += 0.5
    integrate(body, elapsed)


def integrate(body, elapsed):
    dt = max(0.0, elapsed - body['at'])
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
            body['digestive'] += body['nutrition'][material]
        return True
    return False


def lift(body, load):
    capable = not body['restricted'] or body['energy'] >= load
    body['energy'] = max(0.0, body['energy'] - 0.01)
    return capable
