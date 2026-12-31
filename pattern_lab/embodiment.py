"""Bounded, receipt-trained body adviser. No Unity fields or motor names here."""
import json
import math

from . import body_equations as eq

WINDOWS = (4, 16, 64)
# Observation index, response index, direction of benefit, name.
NEEDS = ((3, 0, 1, 'charge'), (40, 10, -1, 'strain'), (41, 7, -1, 'hunger'),
         (42, 8, -1, 'thirst'), (43, 9, -1, 'temperature'))


def embodied(item):
    return (item.get('stream') == 'playground' and len(item.get('sensors') or ()) == 45
            and (item.get('symbols') or [])[:1] == ['body/v3'])


def context(s):
    # Compare the same opportunities, independent of image noise and sound.
    return 'body/' + ''.join(map(str, (int(s[3]>.08)+int(s[3]>.35)+int(s[3]>.8),
        int(s[4]), int(s[5]), int(s[6]<.09)+int(s[6]<.04), int(s[39]>.1), int(s[44]>.1))))


def site(s):
    return '/'.join([str(round(x, 7)) for x in s[:2]] +
                    [str(round(math.atan2(2*s[36]-1, 2*s[37]-1)*4/math.pi) % 8)])


def mean(rows):
    return [sum(col)/len(col) for col in zip(*rows)]


def mse(y, pred):
    return sum((a-b)**2 for a,b in zip(y,pred))/len(y)


def similarity(a,b):
    """Compare sound and color independently. Silence carries no direction."""
    def cosine(u,v):
        norm = math.sqrt(sum(t*t for t in u)*sum(t*t for t in v))
        return sum(x*y for x,y in zip(u,v))/norm if norm else float(u==v)
    return .5*(cosine(a[:6],b[:6])+cosine(a[6:],b[6:]))


def objects(previous, symbols, s):
    # Propagate prior hits through measured motion. Each visible return can
    # confirm at most one track. Predictions never become synthetic sightings.
    dx, dz, yaw = (2*t-1 for t in s[7:10])
    c, sn = math.cos(yaw*math.pi), math.sin(yaw*math.pi)
    tracks = []
    for hue, x, z, age in previous:
        if age < 40:
            x, z = x-4*dx, z-4*dz
            tracks.append([hue, c*x-sn*z, sn*x+c*z, age+1])
    returns = 0
    for symbol in symbols:
        if not symbol.startswith('mark/'):
            continue
        hue, x, z = map(int, symbol.split('/')[1:])
        match = min((o for o in tracks if o[3] and abs(hue-o[0])<=1
                     and math.hypot(o[1]-x,o[2]-z)<1.6),
                    key=lambda o: math.hypot(o[1]-x,o[2]-z), default=None)
        if match:
            returns += int(match[3]>1)
            tracks.remove(match)
        tracks.append([hue, x, z, 0])
    return sorted(tracks, key=lambda o:o[3])[:12], returns


def route(edges, start, goal):
    """Shortest observed path, replanned each turn. Ambiguous exits abstain."""
    if start == goal:
        return []
    exits = {}
    for src, a, dst in edges:
        counts = exits.setdefault(src, {}).setdefault(a, {})
        counts[dst] = counts.get(dst,0)+1
    queue, visited = [(start, [])], {start}
    for src, path in queue:
        if len(path)>=12:
            continue
        for a, counts in exits.get(src, {}).items():
            dst = max(counts, key=counts.get)
            if dst in visited or 2*counts[dst] <= sum(counts.values()):
                continue
            if dst == goal:
                return path+[a]
            visited.add(dst)
            queue.append((dst,path+[a]))
    return None


def empty():
    return dict(tick=0, models={}, history=[], tracks=[], edges=[], trials=[], goal=None,
                question=None, matched=0, refuted=0, expired=0, returns=0, reversals=0,
                error=0., baseline=0., evaluated=0, objectives={})


class BodyMind:
    def __init__(self, db):
        db.execute('CREATE TABLE IF NOT EXISTS body_memory (id INTEGER PRIMARY KEY, body TEXT)')
        row = db.execute('SELECT body FROM body_memory WHERE id=1').fetchone()
        self.d = json.loads(row[0]) if row else empty()
        self.pending = None

    def save(self, db):
        db.execute('INSERT OR REPLACE INTO body_memory VALUES (1,?)',
                   (json.dumps(self.d, allow_nan=False, separators=(',',':')),))

    def begin(self, item, mode):
        d = self.d
        self.pending = None
        self.mode = mode
        self.s = s = item['sensors']
        self.x = eq.features(s)
        self.scene = s[10:34]
        self.context, self.site = context(s), site(s)
        if len(item['actions'])>9:
            raise ValueError('Too many body controls')
        if item.get('reset_context'):
            # A discontinuity invalidates coordinates and paired trials. Keep
            # transferable motor models, never a route across a teleport.
            d.update(edges=[], history=[], tracks=[], question=None, goal=None)
        self.tracks, self.returns = objects(d['tracks'], item['symbols'], s)
        self.predictions = {}
        for a in item['actions']:
            if a not in d['models']:
                m = d['models'][a] = eq.model()
                m.update(windows=[0.]*len(WINDOWS), views=[0.]*3)
            self.predictions[a] = self.predict(a)
        self.need = self.objective()
        self.ask()

    def predict(self, a):
        """One confirmed ledger, read by time, location and matched condition."""
        m = self.d['models'][a]
        rows = [r for r in self.d['history'] if r[2] == a]
        local = [r[3] for r in rows if r[0] == self.site]
        matches = [(similarity(self.scene,r[4]),r[3]) for r in rows if r[1]==self.context]
        matches.sort(key=lambda r:-r[0])
        matched = [y for score,y in matches[:8] if score>=.75]
        formula = eq.propose(m,self.x)
        windows = [mean([r[-1] for r in m['rows'][-w:]]) if m['rows'] else formula for w in WINDOWS]
        index = min(range(len(WINDOWS)),key=m['windows'].__getitem__)
        views = [windows[index],mean(local) if local else None,mean(matched) if matched else None]
        weights = [1.,(1-self.s[38])*len(local)/(2+len(local)),len(matched)/(2+len(matched))]
        # Downweight views with poor real prediction records. A missing view
        # receives neither a loss nor a vote.
        votes = [(formula, 1.5)] + [(v,w*math.exp(eq.clip(20*gain,2.)))
                                   for v,w,gain in zip(views,weights,m['views']) if v]
        predicted = [sum(v[i]*w for v,w in votes)/sum(w for v,w in votes) for i in range(len(formula))]
        return dict(y=predicted, views=views, windows=windows, window=WINDOWS[index],
                    spatial=len(local), matched=len(matched), n=m['n'])

    def objective(self):
        # Hysteresis lets an unresolved need persist past a threshold.
        pressure = {name: (1-self.s[i] if sign>0 else self.s[i]) for i,_,sign,name in NEEDS}
        goal = self.d['goal']
        if goal and pressure[goal]>.45:
            pressure[goal] += .13
        name = max(pressure,key=pressure.get)
        if pressure[name] >= .7 or (name==goal and pressure[name]>.58):
            return name
        return None

    def ask(self):
        """Choose a falsifiable contrast. Probe, control and replication
        must be observed at the same estimated pose and coarse body context.
        """
        d, predictions = self.d, self.predictions
        q = d['question']
        if q and (d['tick']-q['born'] >= 48 or q['probe'] not in predictions
                  or q['control'] not in predictions):
            d['expired'] += 1
            d['question'] = q = None
        self.route, self.request = [], None
        self.goal = self.need or 'explore'
        if self.need:
            self.seek_relief()
            return
        if not q and len(predictions)>1:
            # A relatively still, low-change control is learned, never named.
            def still(a):
                p = predictions[a]
                return sum(abs(p['y'][j]) for j in (0,1,2,5)) + 2/(1+p['n'])
            control = min(predictions,key=still)
            def contrast(a):
                p = predictions[a]
                # Favor unresolved discrepancies, then seek new effects.
                past = sum(t[0]==self.context and t[1]==a for t in d['trials'])
                disagreement = max(abs(u-v) for u,v in zip(p['y'],predictions[control]['y']))
                return (disagreement + 1/(1+p['matched']))/(1+past)
            probe = max((a for a in predictions if a!=control),key=contrast)
            diff = [a-b for a,b in zip(predictions[probe]['y'],predictions[control]['y'])]
            field = max(range(len(diff)),key=lambda i:abs(diff[i]))
            q = dict(site=self.site, context=self.context, scene=self.scene,
                     born=d['tick'], probe=probe,
                     control=control, field=field, delta=diff[field], observations=[])
            d['question'] = q
        if q:
            self.route = route(d['edges'],self.site,q['site'])
            if self.route:
                self.goal, self.request = 'return', self.route[0]
            elif (self.route == [] and self.context==q['context']
                  and similarity(self.scene,q['scene'])>=.75):
                self.goal = ('probe','control','replicate')[len(q['observations'])]
                self.request = q['control'] if self.goal=='control' else q['probe']
            elif self.route is None:
                self.request = self.inverse_step(q['site'])
                if self.request:
                    self.goal = 'return'

    def inverse_step(self, target):
        # When no confirmed route exists, consider one reversible step using
        # learned motion. It never inserts an imagined edge into the graph.
        def decode(key):
            u,v,h = map(float,key.split('/'))
            return 12*math.tan((u-.5)*math.pi),12*math.tan((v-.5)*math.pi),h*math.pi/4
        x,z,heading = decode(self.site)
        tx,tz,th = decode(target)
        if math.hypot(tx-x,tz-z)>5:
            return None
        def cost(stride,turn):
            angle = heading + turn*math.pi/5
            distance = math.hypot(tx-x-.8*stride*math.sin(angle),tz-z-.8*stride*math.cos(angle))
            return distance + .4*(1-math.cos(th-angle))
        estimates = {a:cost(p['y'][1],p['y'][2]) for a,p in self.predictions.items() if p['n']>=2}
        if estimates and min(estimates.values())+.03<cost(0.,0.):
            return min(estimates,key=estimates.get)

    def seek_relief(self):
        # Revisit a place only if the same action improved this need there
        # more than once and outperformed what is available here.
        _,j,sign,_ = next(n for n in NEEDS if n[3]==self.need)
        best = max(sign*p['y'][j] for p in self.predictions.values())
        sources = {}
        for place,_,action,y,_ in self.d['history']:
            sources.setdefault((place,action),[]).append(sign*y[j])
        ranked = sorted(((sum(v[-4:])/len(v[-4:]),k) for k,v in sources.items()
                         if len(v)>=2 and min(v[-2:])>0),reverse=True)
        for observed,(place,action) in ranked[:4]:
            if observed<=best+.02:
                break
            path = route(self.d['edges'],self.site,place)
            if path is not None:
                self.route = path
                self.request = path[0] if path else action
                return

    def value(self, y):
        # Stocks are scaled by 32 in the closed equation language. Normalize
        # tiny changes before weighting them by actual biological urgency.
        total = 0.
        for i,j,sign,name in NEEDS:
            pressure = 1-self.s[i] if sign>0 else self.s[i]
            # Resource gathering at high reserves should not displace inquiry.
            total += (pressure**2 + .55*(name==self.need))*math.tanh(5*sign*y[j])
        return eq.clip(total)

    def rollout(self, a):
        """Compare three short, hypothetical continuations. No learning here."""
        p = self.predictions[a]
        y = p['y']
        score = self.value(y)
        if not self.need or not p['n']:
            return score
        rivals = sorted((b for b,v in self.predictions.items() if v['n']),
                        key=lambda b:self.value(self.predictions[b]['y']),reverse=True)[:3]
        # Compare the continuation to the best currently available action.
        # Common future gains should not saturate all the first-action votes.
        baseline = self.value(self.predictions[rivals[0]]['y'])
        state = list(self.s)
        for step in (1,2):
            for i,j,_,_ in NEEDS:
                state[i] = max(0., min(1., state[i]+y[j]/32))
            state[4:6] = [y[4],y[3]]
            state[8:10] = [.5+y[1]/10,.5+y[2]/10]
            state[39] = max(0.,min(1.,state[39]+y[5]))
            state[44] = y[6]
            x = eq.features(state)
            y = max((eq.propose(self.d['models'][b],x) for b in rivals),key=self.value)
            score += .55**step*(self.value(y)-baseline)
        return score

    def adjust(self, scores):
        self.bonuses = {}
        for a,row in scores.items():
            p = self.predictions[a]
            confidence = p['n']/(p['n']+2)
            utility = self.rollout(a)*confidence
            novelty = .09/math.sqrt(1+p['matched'])
            # Reacquiring a lost sight is an opportunity to challenge memory.
            if not self.need and any(o[3] for o in self.tracks):
                # Prefer a turn that would bring a remembered feature closer
                # to the center of the field of view, according to this motor.
                _,x,z,_ = next(o for o in self.tracks if o[3])
                angle = math.atan2(x,z)
                improvement = math.cos(angle-p['y'][2]*math.pi/5)-math.cos(angle)
                novelty += .12*max(0.,improvement)/(1+p['spatial'])
            vote = eq.clip(1.25*utility + novelty + .42*(a==self.request), 1.5)
            self.bonuses[a] = vote
            if self.mode == 'active':
                row['score'] += vote

    def commit(self, action, plan):
        # Central may override the suggestion. Grade only the actual control.
        without = {a:r['score']-(self.bonuses[a] if self.mode=='active' else 0.)
                   for a,r in plan.items()}
        self.pending = dict(action=action, suggestion=max(self.bonuses,key=self.bonuses.get),
            pivotal=without[action]+1e-7<max(without.values()) and
                    plan[action]['score']>=max(r['score'] for r in plan.values()))

    def compare(self, a, y):
        q, d = self.d['question'], self.d
        if not q or self.goal not in ('probe','control','replicate') or a!=self.request:
            return 'pending' if q else 'none'
        q['observations'].append(y)
        if len(q['observations'])<3:
            return 'pending'
        first, control, repeat = q['observations']
        j = q['field']
        # Unknown signs are exploratory. Replication must still agree.
        a1, a2 = first[j]-control[j], repeat[j]-control[j]
        consistent = (min(abs(a1),abs(a2))>.03 and a1*a2>0 and
                      (abs(q['delta'])<.03 or a1*q['delta']>0))
        d['matched' if consistent else 'refuted'] += 1
        # The alternative hypothesis is equal effects under both controls.
        # Grade the frozen difference against the second probe only.
        d['contrast_gain'] = d.get('contrast_gain',0.) + a2**2-(q['delta']-a2)**2
        d['trials'].append([q['context'],q['probe'],q['control'],j,a1,a2])
        del d['trials'][:-32]
        d['question'] = None
        return 'consistent' if consistent else 'inconsistent'

    def confirm(self, after, novelty):
        if not self.pending or not isinstance(after,list) or len(after)!=45 or any(
                type(v) not in (int,float) or not 0<=v<=1 for v in after):
            raise ValueError('Missing body receipt')
        issued, self.pending = self.pending, None
        a = issued['action']
        p, d = self.predictions[a], self.d
        m = d['models'][a]
        y = eq.response(self.s,after)
        reward = round(eq.clip(.2*novelty + .8*self.value(y)),5) if self.mode=='active' else novelty
        q = d['question']
        result = self.compare(a,y)
        d.update(tick=d['tick']+1, goal=self.need, tracks=self.tracks, returns=d['returns']+self.returns)
        d['objectives'][self.goal] = d['objectives'].get(self.goal,0)+1
        d['reversals'] += int(issued['pivotal'])
        if m['n']:
            d['error'] += mse(y,p['y'])
            d['baseline'] += mse(y,m['mean'])
            d['evaluated'] += 1
            for key in ('windows','views'):
                for i, prediction in enumerate(p[key]):
                    if prediction is not None:
                        loss = mse(y,prediction)
                        observed = loss if key=='windows' else mse(y,m['mean'])-loss
                        m[key][i] += .08*(observed-m[key][i])
        # Report the formula actually consulted, before rotating challengers.
        rule = eq.best(m['rules'][0])
        formula = eq.describe(rule) if rule else ''
        shifts = m['shifts']
        eq.advance(m,self.x,y)
        if m['shifts']>shifts:
            m.update(windows=[0.]*len(WINDOWS), views=[0.]*3)
            d['history'] = [r for r in d['history'] if r[2]!=a]
            d['edges'] = [r for r in d['edges'] if r[1]!=a]
            d['question'] = None
        d['history'].append([self.site,self.context,a,y,self.scene])
        del d['history'][:-192]
        d['edges'].append([self.site,a,site(after)])
        del d['edges'][:-512]
        models = list(d['models'].values())
        return reward, dict(**issued, mode=self.mode, goal=self.goal, request=self.request,
            probe=q['probe'] if q else None, control=q['control'] if q else None,
            test=eq.TARGETS[q['field']] if q else '', result=result, route=len(self.route or []),
            contrast=q['delta'] if q else 0., contrastGain=d.get('contrast_gain',0.),
            age=d['tick']-q['born'] if q else 0, matched=d['matched'], refuted=d['refuted'],
            expired=d['expired'], reversals=d['reversals'], window=p['window'], spatial=p['spatial'],
            comparable=p['matched'], samples=p['n'], tracks=sum(o[3]>0 for o in self.tracks),
            returns=d['returns'], shifts=sum(r['shifts'] for r in models),
            forecast=max(0.,eq.clip(self.s[3]+p['y'][0]/32)), actual=after[3], before=self.s[3],
            formula=formula, generated=sum(r['generated'] for r in models),
            comparisons=sum(r['comparisons'] for r in models), gain=sum(r['gain'] for r in models),
            evaluated=d['evaluated'], error=d['error'], baseline=d['baseline'],
            vote=self.bonuses[a], objectives=dict(d['objectives']))
