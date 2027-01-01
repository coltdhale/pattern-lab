"""Reproduction experiments proposed to Central from observed capabilities.

No motor semantics, desired sensor values, resource objective or synthetic
receipts. An experiment asks whether a previously seen effect is recoverable.
All persisted plans and forecast grades advance only on confirmed controls.
"""
from collections import deque
import math

from .capabilities import Capabilities, enabled, outcomes, readings
from .forecast_search import grade, predict
from .temporal_forecasts import TemporalForecasts
from .central import DISCOUNT

MAX_DEPTH = 32
MAX_WORK = 384
MAX_GOALS = 16


def simulation(model, menu, start, motor, token, remembered=()):
    """Breadth-first alternatives, grouped by first control for comparison.

    Project only dimensions on which observed capabilities depend. A node is
    a prediction, not a case. Validate a reusable sequence against the current
    model before including it. Replan from actual readings on every step.
    """
    guard = model.rules.get(motor,{}).get(token)
    if not guard or motor not in menu:
        return {}
    dimensions = sorted({r['channel'] for rules in model.rules.values() for r in rules.values()})
    paths = {}
    def consider(x, prefix):
        local = model.predict(motor,x)
        if not enabled(guard,x) or not local or local['counts'].get(token,0)<2:
            return False
        path = prefix+[motor]
        if path[0] not in paths or len(paths[path[0]])>len(path):
            paths[path[0]] = path
        return True
    if consider(start,[]):
        return paths
    if remembered and len(remembered)<=MAX_DEPTH and remembered[-1]==motor:
        x = start
        for a in remembered[:-1]:
            x = model.interventions(menu,x).get(a)
            if x is None:
                break
        if x is not None:
            consider(x,remembered[:-1])
    queue = deque([(start,[])])
    visited = set()
    work = 0
    while queue and work < MAX_WORK:
        x, prefix = queue.popleft()
        for a, after in model.interventions(menu,x).items():
            work += 1
            if work>MAX_WORK:
                break
            first = prefix[0] if prefix else a
            if first in paths and len(paths[first]) <= len(prefix)+2:
                continue
            if all(abs(x[j]-after[j])<1e-5 for j in dimensions):
                continue
            key = (first, *(round(after[j],5) for j in dimensions))
            if key in visited:
                continue
            visited.add(key)
            path = prefix+[a]
            if not consider(after,path) and len(path)+1 < MAX_DEPTH:
                queue.append((after,path))
    return paths


def probability(local, token):
    return (local['counts'].get(token,0)+1)/(local['n']+2) if local else .5


class Investigations:
    def __init__(self, data):
        self.data = data
        self.model = Capabilities(data.setdefault('transitions',{}))
        self.bank = data.setdefault('equations',{})
        self.temporal = TemporalForecasts(data.setdefault('temporal',{}),self.bank,DISCOUNT)
        self.skills = data.setdefault('skills',{})
        data.setdefault('questions',[])
        data.setdefault('steps',0)
        data.setdefault('resolved',0)
        data.setdefault('expired',0)
        data.setdefault('active',None)

    def begin(self, sensors, menu, reset):
        d = self.data
        if reset:
            # The physical scene is discontinuous. Reusable knowledge stays,
            # unfinished sequences must never cross the break.
            d['questions'].clear()
            d['active'] = None
        self.x, self.menu = readings(sensors), list(menu)
        self.state = self.model.state(self.x)
        self.temporal.begin(self.state,menu,reset)
        self.goal, self.paths = None, {}
        self.probes = {}
        self.memory = {}
        self.plan_forecast = None
        for a in menu:
            rows = self.model.cases.get(a,[])
            local = self.model.predict(a,self.x)
            if local:
                # Compare several ways to retrieve the next reward.
                def estimate(seq):
                    return (1+sum(row['reward'] for row in seq)/len(seq))/2
                self.memory[a] = predict(self.bank,'recall',[
                    estimate(rows), (1+local['reward'])/2, estimate(rows[-4:]), estimate(rows[-16:])])
            for token, rule in self.model.rules.get(a,{}).items():
                count = sum(token in r['effects'] for r in rows)
                recent = rows[-8:]
                self.probes[a,token] = predict(self.bank,'effect',[
                    (count+1)/(len(rows)+2), probability(local,token),
                    (1+sum(token in r['effects'] for r in recent))/(2+len(recent)),
                    float(enabled(rule,self.x))])
        questions = sorted(d['questions'],key=lambda q:(
            q['key']!=d['active'], q['failures'], q['born']))
        for q in questions:
            motor, token = q['motor'],q['token']
            if (motor,token) not in self.probes:
                continue
            paths = simulation(self.model,menu,self.x,motor,token,self.skills.get(q['key'],[]))
            if paths:
                self.goal,self.paths = q,paths
                break
        self.best = min(self.paths.values(),key=len,default=[])
        self.horizon = min(MAX_DEPTH,2**math.ceil(math.log2(max(1,len(self.best))))) if self.best else 0
        if self.goal:
            q = self.goal
            strength = self.model.rules[q['motor']][q['token']]['confidence']
            self.plan_forecast = predict(self.bank,'sequence',[
                .5,strength,1/(1+q['failures']),1/len(self.best)])
        return self.state

    def allowance(self, action, offers):
        """Divide one allowance between residual uncertainty and a useful probe.

        Agreement on a repeated failure reduces exposure. Disagreement matters
        most when a new result can distinguish two predictions of this effect.
        """
        uncertainty = self.model.inquiry(action,self.x)
        for (a,_),f in self.probes.items():
            if a == action:
                p = f['estimate']
                spread = max(f['values']['x0'], f['values']['x1'])-min(f['values']['x0'], f['values']['x1'])
                uncertainty *= 1 + spread*4*p*(1-p)
        if offers:
            # Return estimates are on [-1,1]. Outliers cannot keep lifting a
            # well understood control independently of its evidence.
            uncertainty *= 1+(max(offers.values())-min(offers.values()))/2
        if not self.goal:
            return min(1.,uncertainty)
        path = self.paths.get(action)
        strength = self.plan_forecast['estimate']
        probe = (len(self.best)/len(path))**2 if path else 0.
        return min(1.,(1-strength)*uncertainty + strength*probe)

    def _finish(self, q, success):
        d = self.data
        if q.get('forecast'):
            grade(self.bank,q['forecast'],float(success))
        if success:
            d['resolved'] += 1
            if q['sequence']:
                self.skills[q['key']] = q['sequence']
                if len(self.skills)>64:
                    self.skills.pop(next(iter(self.skills)))
        else:
            q['failures'] += 1
            q['sequence'] = []
            q.pop('forecast',None)
        if success or q['failures']>=3:
            d['questions'].remove(q)
            d['expired'] += int(not success)
        d['active'] = None

    def confirm(self, action, after, effect, reward):
        tokens = outcomes(effect)
        self.temporal.confirm(action,reward)
        d = self.data
        d['steps'] += 1
        tick = d['steps']
        q = self.goal
        status = 'idle'
        if action in self.memory:
            grade(self.bank,self.memory[action],(reward+1)/2)
        for (motor,token),f in self.probes.items():
            if motor==action:
                grade(self.bank,f,float(token in tokens))
        for pending in d['questions']:
            if pending is not q:
                pending['sequence'] = []
                pending.pop('forecast',None)
        if q:
            planned = self.paths.get(action)
            d['active'] = q['key']
            if planned:
                if not q['sequence']:
                    q['forecast'] = self.plan_forecast
                q['sequence'].append(action)
                status = 'pursuing'
            else:
                # A different intervention invalidates a predicted sequence.
                q['sequence'] = []
                q.pop('forecast',None)
                status = 'suspended'
            if q['motor']==action and q['token'] in tokens:
                status = 'resolved'
                self._finish(q,True)
            elif (planned and len(planned)==1) or len(q['sequence'])>=MAX_DEPTH:
                self._finish(q,False)
                status = 'abandoned' if q not in d['questions'] else 'reconsidering'
        elif d['questions']:
            status = 'suspended'
        self.model.observe(action,self.x,readings(after),tokens,reward)
        for old in list(d['questions']):
            if tick-old['born']>=MAX_DEPTH*3:
                d['questions'].remove(old)
                if d['active']==old['key']:
                    d['active'] = None
                d['expired'] += 1
                if old is q:
                    status = 'expired'
        # Only a difference in the outcomes of a control opens a question.
        # A failure is evidence, never an artificial punishment.
        for token, guard in self.model.rules[action].items():
            key = action+'/'+token
            if (token not in tokens and not enabled(guard,self.x) and
                    not any(old['key']==key for old in d['questions']) and
                    len(d['questions']) < MAX_GOALS and not (q and q['key']==key)):
                d['questions'].append(dict(key=key,motor=action,token=token,born=tick,
                                           failures=0,sequence=[]))
        return dict(state=self.state, status=status, target=q['token'] if q else None,
                    motor=q['motor'] if q else None, route=self.paths.get(action,self.best),
                    horizon=self.horizon, credit=self.temporal.best or 0, alternatives=len(self.paths), open=len(d['questions']),
                    resolved=d['resolved'], expired=d['expired'], skills=len(self.skills),
                    recall=self.memory[action]['winner'] if action in self.memory else None)
