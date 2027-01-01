"""Audit the real planner decision, including non-maximizing choices."""
from collections import Counter
import math
import re

from .live_intentions import anchor
from .research import ROLES, METHODS

TERMS = ('utility','exploration','progress','bonus','priority','repeat','intention',
         'context','other','research')
CATEGORIES = ('assignment','question','deferred','prediction','exploration','evaluation','uncertainty')
KEYS = {r+'/'+m for r in ROLES for m in METHODS[r]}


def purpose(item, action, plan, study, behavior, routing, intention, proposal):
    parts = {}
    for key, row in plan.items():
        terms = [row[t] for t in TERMS[:5]]
        terms.extend([-row['repeat_cost'], row.get('intention_bonus', 0.),
                      row.get('advice',{}).get('adjustment', 0.)])
        # Include continuation and any optional controller adjustment.
        terms.extend([row['score']-sum(terms)-row['research'],row['research']])
        parts[key] = [round(x, 7) for x in terms]
    selected = plan[action]
    objective = selected.get('objective')
    central = selected.get('central',False)
    focus = study.focus if study and not central and not item.get('goal') else None
    question = focus['key'] if focus else None
    attempt = bool(question and action in study.routes and study.source == 'pursuit')
    if central:
        # Describe the actual ranking, without inventing a goal for Kev.
        high = max(r['score']-r['exploration'] for r in plan.values())
        category = ('uncertainty' if selected['score']-selected['exploration']+1e-7<high
                    else 'evaluation')
    elif item.get('goal'):
        category = 'assignment'
    elif attempt:
        category = 'question'
    elif question:
        category = 'deferred'
    elif objective:
        category = 'prediction'
    else:
        category = 'exploration'
    via = ('routing' if routing and routing['changed'] else
           'probe' if behavior and behavior.get('probe') else 'score')
    # A strict reversal with all other terms held fixed. This is a score
    # ablation, not a new simulation or a claim about alternative outcomes.
    rivals = [a for a in plan if a != action]
    pivotal = []
    if via == 'score' and rivals:
        for i, term in enumerate(TERMS):
            if any(plan[a]['score']-parts[a][i] > selected['score']-parts[action][i]+1e-6
                   for a in rivals):
                pivotal.append(term)
    route = intention['action'] if intention else selected.get('experiment_route')
    if not central and not route and proposal and not proposal.get('masked') and proposal.get('actions'):
        route = proposal['actions'][0]
    ties = sum(row['score'] == selected['score'] for row in plan.values())
    return dict(category=category, via=via, ties=ties, route=route, parts=parts, pivotal=pivotal,
                site=anchor(item)[:16], target=question[0][:16] if question else None,
                experiment=question[1] if question else None,
                objective=objective['action'] if objective else selected.get('experiment_motor'))


def bounded(x, limit):
    return type(x) in (int,float) and math.isfinite(x) and abs(x) <= limit


def integer(x):
    return type(x) is int and 0 <= x < 2**53


def check_purpose(result, menu):
    p, r = result.get('purpose'), result.get('research')
    if (not menu or not isinstance(p,dict)
            or not isinstance(result.get('votes'),dict)
            or not integer(p.get('ties')) or not 1 <= p['ties'] <= len(menu)
            or set(p) != {'category','ties','via','route','parts','pivotal','site','target','experiment','objective'}
            or p['category'] not in CATEGORIES or p['via'] not in ('routing','probe','score')
            or p['route'] is not None and p['route'] not in menu
            or not isinstance(p['parts'],dict) or set(p['parts']) != set(menu)
            or not isinstance(p['pivotal'],list) or len(p['pivotal'])>len(TERMS)
            or any(k not in TERMS for k in p['pivotal'])
            or any(not isinstance(p[k],str) or not re.fullmatch('[a-f0-9]{16}',p[k])
                   for k in ('site','target') if k=='site' or p[k] is not None)
            or any(not isinstance(p[k],str) or not 0<len(p[k])<=100 or not p[k].isprintable()
                   for k in ('experiment','objective') if p[k] is not None)
            or any(not isinstance(row,list) or len(row)!=len(TERMS)
                   or any(not bounded(n,1e8) for n in row)
                   or not bounded(result['votes'].get(k),1e8)
                   or abs(sum(row)-result['votes'][k])>.0001 for k,row in p['parts'].items())):
        raise ValueError('Invalid decision audit')
    counts = ('replicas','imagined','discoveries','failures','forecasts')
    if (not isinstance(r,dict)
            or set(r) != {'lead','rehearsal','base','predicted','gains','capacity','methods','idea','accepted','changed',*counts}
            or r['lead'] not in ROLES or not bounded(r['base'],1)
            or any(type(r[k]) is not bool for k in ('changed','capacity'))
            or any(not integer(r[k]) for k in counts)
            or not isinstance(r['methods'],list) or len(r['methods'])!=3
            or any(m not in METHODS[k] for k,m in zip(ROLES,r['methods']))
            or not isinstance(r['accepted'],list) or len(r['accepted'])>len(KEYS)
            or any(not isinstance(k,str) or k not in KEYS for k in r['accepted'])
            or not isinstance(r['predicted'],dict) or set(r['predicted'])-KEYS
            or len(r['predicted']) != r['forecasts']
            or any(not bounded(v,1.000001) for v in r['predicted'].values())
            or not isinstance(r['gains'],dict) or set(r['gains'])-KEYS
            or any(not isinstance(v,list) or len(v)!=3 or not integer(v[0])
                   or not bounded(v[1],4.001*v[0]) or not bounded(v[2],4.001) for v in r['gains'].values())):
        raise ValueError('Invalid research record')
    paths = r['rehearsal']
    if paths is not None and (not isinstance(paths,list) or len(paths)!=2
            or any(not isinstance(path,list) or not 1<=len(path)<=6 for path in paths)
            or any(not isinstance(row,(tuple,list)) or len(row)!=3
                   or not isinstance(row[0],str) or not re.fullmatch('[a-f0-9]{16}',row[0])
                   or not isinstance(row[1],str) or not 0<len(row[1])<=100 or not row[1].isprintable()
                   or not bounded(row[2],1) for path in paths for row in path)):
        raise ValueError('Invalid simulation record')
    idea = r['idea']
    if idea is not None and (not isinstance(idea,dict) or set(idea) != {'action','method','novelty'}
            or idea['method'] not in METHODS['creative'] or idea['action'] not in menu
            or not bounded(idea['novelty'],1) or idea['novelty'] <= 0):
        raise ValueError('Invalid creative proposal')


def record(metrics, event, inputs):
    """One denominator per playground choice. Ground target names outside the learner."""
    p = event.get('purpose')
    if not p:
        return
    r = event['research']
    roll = metrics.setdefault('purpose', dict(start=event['number'], total=0, counts={}, recent=[],
                                              assigned_routes=0, tests=0, changes=0, ideas=0,
                                              overrides=0, motives={}, sites={}, terms=list(TERMS)))
    if len(roll['sites']) < 256:
        roll['sites'][p['site']] = event['input'].split(' · ')[1] if ' · ' in event['input'] else p['site']
    kind = p['category']
    roll['total'] += 1
    roll['counts'][kind] = roll['counts'].get(kind,0)+1
    roll['recent'] = (roll['recent']+[kind])[-256:]
    roll['window'] = dict(Counter(roll['recent']))
    roll['assigned_routes'] += int(kind=='assignment' and p['route']==event['action'])
    roll['tests'] += int(kind=='question' and event['study']['status']=='attempted')
    roll['changes'] += int(r['changed'])
    roll['ideas'] += int(bool(r['idea']))
    roll['overrides'] += int(p['via']!='score')
    for key in p['pivotal']:
        roll['motives'][key] = roll['motives'].get(key,0)+1
    fields = dict(x.split('/',1) for x in inputs.get('symbols',[]) if '/' in x)
    tip = event.get('opportunity')
    roll['latest'] = dict(number=event['number'], action=event['action'], purpose=p,
                          opportunity=tip if tip and tip.get('followed') else None,
                          votes=event['votes'], research=r, wanted=fields.get('wanted'),
                          recipient=fields.get('recipient'), goal=inputs.get('goal'))


def context_sample(world):
    """Ground truth for later study. Never included in a worker request."""
    body = world.get('body') or {}
    farm = world.get('farm') or {}
    sample = dict(step=world['steps'], tile=world['tile'], hand=world['hand'],
                  items=world['items'], doors=[door['open'] for door in world['doors']],
                  company={k:[v['tile'],v['item']] for k,v in world['inhabitants'].items()},
                  request=world.get('request'), energy=body.get('energy'),
                  digestive=body.get('digestive'), effort=body.get('effort'),
                  food=farm.get('food'), water=farm.get('water'), seeds=farm.get('seeds'),
                  beds={k:[v['planted'],v['growth'],v['moisture'],v['dry']]
                        for k,v in farm.get('beds',{}).items()})
    # action execution mutates the world and nested records in place
    return dict(sample, items=dict(sample['items']),
                effort=dict(sample['effort']) if sample['effort'] else None,
                request=dict(sample['request']) if sample['request'] else None)
