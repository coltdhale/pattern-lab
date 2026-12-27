"""Small garden beds in the existing world. Only the supervisor runs the ecology."""

BEDS = (8, 9, 10, 17)
TICK = 6
CAPACITY = 8


def bed():
    return dict(planted=False, growth=0, moisture=0, dry=0, lost=False)


def install(world, elapsed):
    if 'farm' not in world:
        world['farm'] = dict(tick=int(elapsed//TICK), beds={str(i):bed() for i in BEDS},
                             seeds=6, water=CAPACITY, food=0, rain=False, harvests=0,
                             failures=0, returned=0, last=None)


def advance(farm, elapsed, half_day):
    """Catch up every elapsed tick, including time spent outside the garden."""
    until = int(elapsed//TICK)
    for t in range(farm['tick']+1,until+1):
        light = int(t*TICK//half_day)%2 == 0
        # Deterministic weather has no dependence on the learner's actions.
        rain = ((t//2)*17+11)%31 < 4
        farm.update(tick=t,rain=rain)
        if rain:
            farm['water'] = min(CAPACITY, farm['water']+2)
        if t*TICK % (2*half_day) == 0:
            farm['seeds'] = min(CAPACITY,farm['seeds']+1)
        for plot in farm['beds'].values():
            if rain:
                plot['moisture'] = min(6,plot['moisture']+1)
            if not light:
                continue
            if plot['planted'] and not plot['lost']:
                if plot['moisture']:
                    plot.update(growth=min(4,plot['growth']+1),dry=0)
                else:
                    plot['dry'] += 1
                    if plot['dry'] >= 12:
                        plot['lost'] = True
            plot['moisture'] = max(0,plot['moisture']-1)


def stage(plot):
    if not plot['planted']:
        return 'empty'
    if plot['lost']:
        return 'wilted'
    return ('seed','sprout','shoot','flower','ripe')[plot['growth']]


def actions(farm, site):
    plot = farm['beds'].get(site)
    if not plot:
        return []
    options = []
    if plot['planted']:
        options.append('harvest')
    elif farm['seeds']:
        options.append('plant')
    if farm['water'] and plot['moisture']<6:
        options.append('water')
    return options


def symbols(farm, site):
    plot = farm['beds'].get(site)
    if not plot:
        return []
    prefix = [] if farm.get('observed_only') else ['site/'+site]
    return prefix + ['stage/'+stage(plot),'moisture/'+str(plot['moisture']),
            'rain/'+str(int(farm['rain'])), 'seeds/'+str(farm['seeds']),
            'water/'+str(farm['water']), 'food/'+str(farm['food'])]


def interact(farm, site, action, step):
    plot = farm['beds'][site]
    if action not in actions(farm,site):
        raise ValueError('Unavailable farm action')
    result = None
    if action == 'plant':
        plot.update(planted=True, planted_at=step)
        farm['seeds'] -= 1
        detail = 'Seed planted'
    elif action == 'water':
        farm['water'] -= 1
        plot['moisture'] = min(6,plot['moisture']+3)
        detail = 'Watered soil'
    else:
        # One seed spent. A mature plant returns two units of produce.
        produce = 2 if stage(plot)=='ripe' else 0
        result = produce-1
        farm['food'] += produce
        farm['seeds'] = min(CAPACITY,farm['seeds']+produce)
        farm['harvests'] += 1
        farm['failures'] += int(not produce)
        farm['returned'] += int(plot.get('away',False))
        farm['last'] = dict(site=site, stage=stage(plot), age=step-plot['planted_at'],
                            away=plot.get('away',False), produce=produce)
        detail = f"Harvested {produce} · {stage(plot)}"
        farm['beds'][site] = plot = dict(bed(), moisture=plot['moisture'])
    if farm.get('observed_only'):
        # Only physical changes, without an experimenter-supplied site or sign.
        return ['plot',stage(plot),plot['moisture'],produce if action == 'harvest' else None], detail, None
    effect = ['plot',site,stage(plot),plot['moisture'],result]
    return effect, detail, dict(site=site, value=result)
