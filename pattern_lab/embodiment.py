"""Sensory encoding and predictions. No preference, target level or motor policy."""
import json
import math

from . import body_equations as eq
from . import central
from .body_planning import Investigations


def embodied(item):
    return (item.get('stream') == 'playground' and len(item.get('sensors') or ()) == 45
            and (item.get('symbols') or [])[:1] == ['body/v3'])


def context(s):
    # The same coarse quantizer for all retained proprioceptive readings.
    # Preserve full resolution for models. Audio and pixels have their own
    # similarity search rather than creating an exact key for every frame.
    return 'body/' + ''.join(str(min(3,int(4*s[i]))) for i in (3,4,5,6,39,44))


def site(s):
    return '/'.join([str(round(x, 7)) for x in s[:2]] +
                    [str(round(math.atan2(2*s[36]-1, 2*s[37]-1)*4/math.pi) % 8)])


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


class BodyMemory:
    """Translate anonymous motor experience into proposals for Central."""
    def __init__(self, db):
        db.execute('CREATE TABLE IF NOT EXISTS body_memory (id INTEGER PRIMARY KEY, body TEXT)')
        row = db.execute('SELECT body FROM body_memory WHERE id=1').fetchone()
        self.d = json.loads(row[0]) if row else dict(models={}, tracks=[], returns=0,
                                                    physicalLoss=0., physicalBaseline=0., evaluated=0)
        self.investigations = Investigations(self.d.setdefault('investigations',{}))
        self.central = central.Central(self.d.setdefault('central',central.initial()))

    def save(self, db):
        db.execute('INSERT OR REPLACE INTO body_memory VALUES (1,?)',
                   (json.dumps(self.d,allow_nan=False,separators=(',',':')),))

    def begin(self, item, mode):
        self.mode = mode
        self.active = mode=='active'
        reset = bool(item.get('reset_context')) or self.d.get('mode')!=mode
        self.d['mode'] = mode
        self.s = item['sensors']
        self.x = eq.features(self.s)
        self.site = site(self.s)
        self.scene = self.s[10:34]
        self.state = self.investigations.begin(self.s,item['actions'],reset)
        self.central.begin('capability/'+self.state if self.state else context(self.s),reset)
        self.central.investigations = self.investigations
        self.tracks, self.returns = objects([] if reset else self.d['tracks'],item['symbols'],self.s)
        self.predictions = {}
        for a in item['actions']:
            model = self.d['models'].get(a)
            response = eq.propose(model,self.x) if model else None
            self.predictions[a] = response
            self.central.recall(a,self.site,lambda r:similarity(self.scene,r['scene']),response)

    def confirm(self, after, reward, effect=None):
        if not self.central.issued or not isinstance(after,list) or len(after)!=45 or any(
                type(v) not in (int,float) or not 0<=v<=1 for v in after):
            raise ValueError('Missing body receipt')
        a = self.central.issued['action']
        d = self.d
        if a not in d['models']:
            d['models'][a] = eq.model()
        m = d['models'][a]
        prediction = self.predictions[a]
        y = eq.response(self.s,after)
        summary = self.central.confirm(reward,dict(site=self.site,scene=self.scene,response=y))
        summary['inquiry'] = self.investigations.confirm(a,after,effect,reward)
        d['tracks'] = self.tracks
        d['returns'] += self.returns
        if prediction is not None:
            d['physicalLoss'] += mse(y,prediction)
            d['physicalBaseline'] += mse(y,m['mean'])
            d['evaluated'] += 1
        rule = eq.best(m['rules'][0])
        forecast = self.s[3]+(prediction[0]/32 if prediction else 0.)
        summary.update(mode=self.mode,before=self.s[3],forecast=max(0.,min(1.,forecast)),actual=after[3],
                       samples=m['n'],formula=eq.describe(rule) if rule else '',
                       tracks=sum(o[3]>0 for o in self.tracks),returns=d['returns'],
                       physicalLoss=d['physicalLoss'],physicalBaseline=d['physicalBaseline'],
                       evaluated=d['evaluated'])
        eq.advance(m,self.x,y)
        for name in ('generated','comparisons','gain','shifts'):
            summary[name] = sum(model[name] for model in d['models'].values())
        return summary
