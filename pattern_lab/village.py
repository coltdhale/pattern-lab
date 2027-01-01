"""Single, local, replaceable Unity body. Only the supervisor opens a socket."""
import base64
import json
import math
from pathlib import Path
import random
import re
import select
import socket
import time

from .isolation import encoded
from .consequences import quantize

# Fixed for the lifetime of the body. The learner receives anonymous channels only.
MOTORS = ((0,0,False,False), (1,0,False,False), (-1,0,False,False),
          (0,-1,False,False), (0,1,False,False), (1,-.6,False,False),
          (1,.6,False,False), (0,0,True,False), (0,0,False,True))
MENU = tuple(f'm{i}' for i in range(len(MOTORS)))
IDLE = dict(seq=0, move=0, turn=0, jump=False, use=False)
ITEMS = ('Empty','Seed','Watering can','Empty','Produce','Parcel')


def number(v, low, high):
    return type(v) in (int, float) and low <= v <= high


def vector(v, length, low=0., high=1.):
    return isinstance(v, list) and len(v) == length and all(number(x,low,high) for x in v)


def valid(f):
    if not isinstance(f,dict) or type(f.get('protocol')) is not int or f['protocol'] not in (2,3):
        return False
    if f['protocol']==3 and not (
            isinstance(f.get('body'),str) and re.fullmatch('[0-9a-f]{32}',f['body'])
            and type(f.get('revision')) is int and 0<=f['revision']<2**31
            and vector(f.get('organs'),6)):
        return False
    return (all(type(f.get(k)) is int and 0 <= f[k] < 2**31
                    for k in ('tick','stage','applied','deliveries'))
            and f['stage'] < 6 and f.get('item') == ITEMS[f['stage']]
            and type(f.get('grounded')) is bool and type(f.get('contact')) is bool
            and all(number(f.get(k),0,30) for k in ('left','front','right'))
            and all(number(f.get(k),0,1) for k in ('energy','daylight','rain'))
            and vector(f.get('ears'), 6) and vector(f.get('flow'), 3, -1, 1)
            and isinstance(f.get('sight'),list) and len(f['sight']) <= 18 and len(f['sight'])%3 == 0
            and vector(f['sight'],len(f['sight']),-1,1)
            and isinstance(f.get('retina'),str) and len(f['retina']) == 1280
            and re.fullmatch('[a-zA-Z0-9+/]{1280}',f['retina']) is not None)


class Tracks:
    """Short-lived local coordinates from motion and occlusion-tested reflectance samples."""
    def __init__(self):
        self.items = []
        self.next = 0

    def update(self, frame):
        dx, dz, yaw = frame['flow']
        a = yaw * math.pi
        for obj in self.items:
            x, z = obj['x']-dx*4, obj['z']-dz*4
            obj.update(x=math.cos(a)*x-math.sin(a)*z, z=math.sin(a)*x+math.cos(a)*z, age=obj['age']+1)
        self.items = [o for o in self.items if o['age'] <= 50]
        returns = 0
        sight = frame['sight']
        for offset in range(0, len(sight), 3):
            hue, x, z = sight[offset:offset+3]
            x, z = x*30, z*30
            match = min((o for o in self.items if o['age'] and abs(o['hue']-hue)<.05
                         and math.hypot(o['x']-x,o['z']-z)<1.4), key=lambda o: math.hypot(
                         o['x']-x,o['z']-z), default=None)
            if match is None:
                self.next += 1
                match = dict(id=self.next)
                self.items.append(match)
            elif match['age'] > 1:
                returns += 1
            match.update(x=x,z=z,hue=hue,age=0)
        self.items = sorted(self.items, key=lambda o:o['age'])[:12]
        return returns


def integrate(pose, flow):
    # The optical displacement is expressed in the previous local frame.
    x,z,yaw,uncertainty = pose
    dx,dz,turn = flow
    c,s = math.cos(yaw),math.sin(yaw)
    return [x+4*(dx*c+dz*s), z+4*(dz*c-dx*s), math.remainder(yaw+turn*math.pi,2*math.pi),
            min(1.,uncertainty+.006*math.hypot(dx,dz)+.001*abs(turn))]


def organs(frame):
    # Old clients have contact but no measured load. Never use the inventory label.
    return frame['organs'] if frame['protocol']==3 else [0.,0.,0.,0.,0.,float(frame['contact'])]


def senses(frame, pose=(0.,0.,0.,0.)):
    # Real first-person pixels. The existing shape learner accepts binary grids.
    raw = base64.b64decode(frame['retina'])
    grid, colors = [], []
    for y in range(8):
        row = []
        for x in range(10):
            col = [sum(raw[3*((2*y+dy)*20+2*x+dx)+i] for dx in range(2) for dy in range(2))/1020
                   for i in range(3)]
            row.append((col[0]+2*col[1]+col[2])/4)
            if y in (2,5) and x in (1,4,8):
                colors.extend(col)
        grid.append(row)
    light = sum(map(sum,grid))/80
    image = [[int(v>light+.025) for v in row] for row in grid]
    # Keep x/z stable on a turn. Use a smooth bounded mapping of metre cells
    # so the legacy spatial index can consume arbitrarily long paths.
    x,z,yaw,uncertainty = pose
    place = [.5+math.atan(round(v)/12)/math.pi for v in (x,z)]
    sensors = [*place, light, frame['energy'], float(frame['grounded']), float(frame['contact']),
               frame['front']/30, *[(v+1)/2 for v in frame['flow']], *frame['ears'], *colors,
               frame['left']/30, frame['right']/30, (math.sin(yaw)+1)/2, (math.cos(yaw)+1)/2,
               uncertainty, *organs(frame)]
    symbols = ['body/v3']
    for kind, start, end in (('light',2,3), ('energy',3,4), ('surface',4,6),
                             ('range',6,7), ('flow',7,10), ('ear',10,16), ('side',34,36),
                             ('internal',39,45)):
        symbols.extend(f'{kind}/{i-start}/{min(7,int(8*sensors[i]))}' for i in range(start,end))
    for offset in range(0, len(frame['sight']), 3):
        hue, x, z = frame['sight'][offset:offset+3]
        symbols.append(f'mark/{round(hue*20)}/{round(x*30)}/{round(z*30)}')
    return dict(stream='playground', sensors=sensors, image=image, symbols=symbols, actions=list(MENU))


def physical_effect(prev, frame, jitter=None):
    """Keep coincident consequences, including landings during motion."""
    effects = []
    if quantize(organs(prev)[0]*8) != quantize(organs(frame)[0]*8):
        effects.append(['load', quantize(organs(frame)[0]*8)])
    if frame['contact']:
        effects.append(['contact'])
    motion = [quantize(x*10, jitter[i] if jitter is not None else None)
              for i,x in enumerate(frame['flow'])]
    if any(motion):
        effects.append(['motion', *motion])
    if prev['grounded'] != frame['grounded']:
        effects.append(['ground', frame['grounded']])
    if frame['protocol']==3 and quantize(organs(prev)[5]*8) != quantize(organs(frame)[5]*8):
        effects.append(['touch', quantize(organs(frame)[5]*8)])
    if len(effects)>1:
        return ['simultaneous', *effects]
    return effects[0] if effects else None


def frozen(frame):
    return {k:v for k,v in frame.items() if k!='tick'}


def acknowledges(prev, frame, seq):
    if frame['protocol'] != prev['protocol'] or frame['applied'] != seq:
        return False
    return frame['protocol']==2 or (prev['body']==frame['body']
                                    and frame['revision']==prev['revision']+1)


def command(frame, seq, motor):
    move,turn,jump,use = motor
    result = dict(seq=seq, move=move, turn=turn, jump=jump, use=use)
    if frame['protocol']==3:
        result.update(body=frame['body'], basis=frame['revision'])
    return result


def check_agency(report, action):
    # Data crossing back out of the isolated learner is untrusted.
    from .purpose import KEYS
    names = KEYS | {'place','similar','history','recent/4','recent/16','recent/64',
                    'effects','world','immediate','context','specialists','recall',
                    'imagination','answer','continuation','cases','horizon'}
    counts = ('matches','alternatives','span','graded','censored','samples','tracks','returns',
              'shifts','generated','comparisons','evaluated')
    fields = ('loss','baseline','physicalLoss','physicalBaseline','gain','uncertainty')
    estimates = ('estimate','prior','passive','before','forecast','actual')
    if (not isinstance(report,dict) or set(report) != {
            *counts,*fields,*estimates,'mode','action','formula','sources','otherReward','inquiry'}
            or report['action'] != action or report['mode'] not in ('active','shadow')
            or not isinstance(report['formula'],str)
            or not re.fullmatch(r'[a-z0-9. +*/()-]{0,110}',report['formula'])
            or any(type(report[k]) is not int or not 0<=report[k]<2**53 for k in counts)
            or report['alternatives']>report['matches']
            or (not number(report['otherReward'],-1,1) if report['alternatives'] else report['otherReward'] is not None)
            or any(not number(report[k],-1.e16,1.e16) for k in fields)
            or any(not number(report[k],-1,1) for k in estimates)
            or not isinstance(report['sources'],list) or len(report['sources'])>len(names)
            or any(not isinstance(r,list) or len(r)!=5 or not isinstance(r[0],str)
                   or r[0] not in names or not number(r[1],-1,1) or not number(r[2],0,1)
                   or not number(r[3],-1,1) or not number(r[4],-1.e16,1.e16)
                   for r in report['sources'])
            or len(set(r[0] for r in report['sources']))!=len(report['sources'])
            or sum(r[2] for r in report['sources'])>1.000001):
        raise ValueError('Invalid central evidence')
    q = report['inquiry']
    counters = ('horizon','credit','alternatives','open','resolved','expired','skills')
    if (not isinstance(q,dict) or set(q)!={*counters,'state','status','target','motor','route','recall'}
            or q['status'] not in ('idle','pursuing','resolved','reconsidering','suspended','expired','abandoned')
            or any(type(q[k]) is not int or not 0<=q[k]<2**53 for k in counters)
            or q['credit'] not in (0,4,8,16,32) or q['horizon']>32 or q['alternatives']>len(MENU) or q['open']>16 or q['skills']>64
            or any(q[k] is not None and (not isinstance(q[k],str) or not re.fullmatch('[0-9a-f]{16}',q[k]))
                   for k in ('state','target'))
            or q['motor'] not in (None,*MENU)
            or not isinstance(q['route'],list) or len(q['route'])>32
            or any(a not in MENU for a in q['route'])
            or (q['recall'] is not None and (not isinstance(q['recall'],str)
                or not re.fullmatch(r'[a-z0-9(),]{1,22}', q['recall'])))):
        raise ValueError('Invalid investigation evidence')


def score_charge(private, log, forecasts, before, actual):
    # Credit the just-confirmed burst at lag 1, never the next poll.
    history = private.setdefault('charge_predictions',[])
    if not forecasts:
        history.clear()
        return
    history.append([before,[row[3][1] for row in forecasts]])
    del history[:-64]
    for i,lag in enumerate((1,4,16,64)):
        if lag>len(history):
            break
        origin,values = history[-lag]
        summary = log.setdefault('horizons',{}).setdefault(str(lag),dict(n=0,error=0.,baseline=0.))
        summary['n'] += 1
        summary['error'] += (actual-values[i])**2
        summary['baseline'] += (actual-origin)**2


class Port:
    def __init__(self, directory):
        path = Path(directory)/'resident.sock'
        if path.is_socket():
            path.unlink()
        self.sock = socket.socket(socket.AF_UNIX,socket.SOCK_SEQPACKET)
        self.sock.bind(str(path))
        path.chmod(0o660)
        self.sock.listen(2)
        self.peer = None
        self.last = -1
        self.since = 0.

    def drop(self):
        if self.peer:
            self.peer.close()
        self.peer = None
        self.last = -1

    def poll(self, timeout):
        if self.peer and time.monotonic()-self.since > 2 and not select.select([self.peer],[],[],0)[0]:
            self.drop()
        ready = select.select([self.peer or self.sock],[],[],timeout)[0]
        if not ready:
            return None
        try:
            if self.peer is None:
                self.peer, _ = self.sock.accept()
                self.peer.setblocking(False)
                self.since = time.monotonic()
                if not select.select([self.peer],[],[],.03)[0]:
                    return None
            packet = self.peer.recv(8193)
            if not packet or len(packet)>8192:
                self.drop()
                return None
            sent, frame = json.loads(packet)
            now = time.monotonic()
            if not number(sent,now-6,now+.01) or not valid(frame) or frame['tick'] <= self.last:
                self.drop()
                return None
            self.last = frame['tick']
            self.since = now
            return frame
        except (OSError, ValueError, TypeError, OverflowError, RecursionError):
            self.drop()
            return None

    def send(self, command):
        try:
            self.peer.sendall(encoded([self.last, command]))
        except OSError:
            self.drop()

    def close(self):
        self.drop()
        self.sock.close()


class Village:
    """Quiesce the old curriculum once Unity confirms its first executed command."""
    def __init__(self, session, directory):
        self.session = session
        self.port = Port(directory)
        self.log = session.state.setdefault('village', dict(
            adopted=False, issued=0, applied=0, attempts=0, advances=0, deliveries=0,
            unconfirmed=0, reacquired=0, connections=0, motors={}))
        self.log['connected'] = False
        if self.log['adopted']:
            session.speed = 1.
        self.private = session.state.setdefault('wiring', dict(
            layout=random.SystemRandom().sample(range(len(MOTORS)), len(MOTORS))))
        self.pending = self.owner = None
        self.reset = not self.private.get('continuous',False)
        self.pose = self.private.setdefault('pose',[0.,0.,0.,0.])
        self.tracks = Tracks()
        self.next_graph = time.monotonic()+6
        self.next_retry = 0.
        self.retry_count = 0
        self.next_save = 0.
        self.dirty = False

    def close(self):
        self.abandon()
        self.port.close()

    def discontinuity(self):
        self.private['continuous'] = False
        self.private.pop('frozen',None)
        self.private.pop('charge_predictions',None)
        self.private.pop('jitter',None)
        self.pose[:] = [0.,0.,0.,0.]
        self.reset = True
        self.tracks = Tracks()
        self.log['breaks'] = self.log.get('breaks',0)+1

    def abandon(self):
        if self.pending:
            from .resident import journal
            last = self.session.state['recent'][-1]
            self.log['unconfirmed'] += 1
            last['detail'] = 'Execution unconfirmed'
            journal(dict(topic='Village interruption', at=time.time(), forEvent=last['number'],
                         forDecision=last['id'], sequence=self.pending[2]))
            self.pending = None
            self.discontinuity()

    def settle(self, frame):
        from .resident import journal
        from .purpose import record
        prev, action, seq, start = self.pending
        if not acknowledges(prev, frame, seq):
            raise ValueError('Unmatched body receipt')
        self.pending = None
        self.pose[:] = integrate(self.pose, frame['flow'])
        self.private.update(continuous=True, frozen=frozen(frame))
        c = self.log
        if not c['adopted']:
            c.update(adopted=True, first=time.time())
            self.session.speed = 1.
            journal(dict(topic='Body', at=time.time(), body='Unity', first=seq))
        # Client progress is telemetry, never a goal, position or action supplied to the learner.
        motor = MOTORS[self.private['layout'][MENU.index(action)]]
        used = motor[3]
        advanced = used and frame['stage'] == (prev['stage']+1)%6 and (
            frame['deliveries'] == prev['deliveries']+int(prev['stage']==5))
        delivered = advanced and prev['stage'] == 5
        c['applied'] += 1
        c['attempts'] += int(used)
        c['advances'] += int(advanced)
        c['deliveries'] += int(delivered)
        c['motors'][action] = c['motors'].get(action,0)+1
        c['reacquired'] += self.tracks.update(frame)
        c['depleted'] = c.get('depleted',0)+int(frame['energy']<.05)
        c['monitored'] = c.get('monitored',0)+1
        c['recoveries'] = c.get('recoveries',0)+int(frame['energy']>prev['energy']+.0005)
        jitter = self.private.setdefault('jitter',{}).setdefault(action,[[],[],[]])
        effect = physical_effect(prev, frame, jitter)
        feedback = self.session.worker.call('experience', effect=effect, task=False,
                                            success=None, consequence=None,
                                            after=senses(frame,self.pose)['sensors'])
        reward = feedback['reward']
        if not number(reward, -1, 1):
            raise ValueError('Invalid exploration feedback')
        predicted = feedback['forecast']['correct']
        if predicted is not None:
            c['forecasts'] = c.get('forecasts', 0)+1
            c['hits'] = c.get('hits', 0)+int(predicted)
        if self.session.step_clock:
            self.session.offset += .18
        c.update(reward=round(reward,5), lastApplied=seq, energy=frame['energy'],
                 lastEffect=effect, confirmedAction=action, confirmedEvent=self.session.state['recent'][-1]['number'],
                 organs=organs(frame), protocol=frame['protocol'], drift=self.pose[3],
                 receiptMs=round((time.monotonic()-start)*1000,1))
        last = self.session.state['recent'][-1]
        last.update(reward=reward, detail='Delivered' if delivered else 'Progress' if advanced else 'Executed')
        score_charge(self.private,c,last.get('reading_forecasts'),prev['energy'],frame['energy'])
        agency = feedback.get('agency')
        if agency is not None:
            check_agency(agency,action)
            c['agency'] = agency
        else:
            c.pop('agency',None)
        if last.get('purpose'):
            record(c,last,{})
            lead = last['research']['lead']
            leads = c.setdefault('leads',{})
            leads[lead] = leads.get(lead,0)+1
        else:
            c.pop('purpose',None)
        self.reset = False
        journal(dict(topic='Village feedback', at=time.time(), forEvent=last['number'], forDecision=last['id'],
                     sequence=seq, revision=frame.get('revision'), agency=agency, energy=frame['energy'],
                     organs=organs(frame), receipt_ms=c['receiptMs'], retries=self.retry_count,
                     attempted=used, advanced=advanced, delivered=delivered, effect=effect, reward=reward))

    def step(self, frame):
        now = time.monotonic()
        s, c = self.session, self.log
        if self.owner is not self.port.peer:
            self.owner = self.port.peer
            c['connections'] += 1
        c.update(connected=True, lastFrame=time.time(), tick=frame['tick'])
        if not c['adopted'] and s.state['playground'].get('request'):
            self.port.send(IDLE)
            return
        if self.pending:
            prev, action, seq, start = self.pending
            if acknowledges(prev,frame,seq):
                self.settle(frame)
            elif frozen(frame)==frozen(prev):
                # A lost response is retried with exactly the same command.
                # The client must reject already applied sequence numbers.
                if now-start < (12 if frame['protocol']==3 else 3):
                    if now>=self.next_retry and self.retry_count<4:
                        self.next_retry = now+.6
                        self.retry_count += 1
                        c['retries'] = c.get('retries',0)+1
                        self.port.send(self.outgoing)
                    else:
                        self.port.send(IDLE)
                    return
                self.abandon()
            elif (frame['protocol']==prev['protocol']==3 and frame['body']==prev['body']
                  and frame['revision']<=prev['revision']):
                self.port.send(IDLE)
                return
            else:
                self.abandon()
        old = self.private.get('frozen')
        if old and frozen(frame)!=old:
            if (frame['protocol']==old['protocol']==3 and frame['body']==old['body']
                    and frame['revision']<=old['revision']):
                # A stale poll must never move the local clock backwards.
                self.port.send(IDLE)
                return
            self.discontinuity()
        if 'frozen' not in self.private:
            self.private['frozen'] = frozen(frame)
            self.tracks.update(frame)
        # Checkpoints compact completed evidence. Never cross this boundary
        # between issuing a command and receiving its execution receipt.
        if not self.pending and self.dirty and c['adopted'] and now >= self.next_save:
            self.port.send(IDLE)
            self.save()
            return
        if self.pending or now < getattr(self, 'next_choice', 0):
            self.port.send(IDLE)
            return
        self.next_choice = now+.14
        if max(frame['applied'],frame.get('revision',0),self.private.get('sequence',0))>=2**31-1:
            self.port.send(IDLE)
            return
        inputs = senses(frame,self.pose)
        inputs['reset_context'] = self.reset
        event = s.observe('Village', inputs, 'First-person vision and local senses')
        action = event['action']
        seq = max(event['number'],frame['applied']+1,self.private.get('sequence',0)+1)
        self.private['sequence'] = seq
        elapsed = round(1000*(time.monotonic()-now), 2)
        c['issued'] += 1
        self.dirty = True
        self.outgoing = command(frame,seq,MOTORS[self.private['layout'][MENU.index(action)]])
        self.retry_count = 0
        self.next_retry = time.monotonic()+.6
        self.pending = frame, action, seq, time.monotonic()
        self.port.since = time.monotonic()
        self.port.send(self.outgoing)
        seen = sum(not obj['age'] for obj in self.tracks.items)
        c.update(sensor='20 × 16 RGB', ears=frame['ears'], energy=frame['energy'], daylight=frame['daylight'],
                 rain=frame['rain'], seen=seen, remembered=len(self.tracks.items)-seen,
                 inventory=frame['item'], stage=frame['stage'], motor=action, latency=elapsed,
                 observed=frame['deliveries'])
        s.state['cycle'] += 1
        if now>=self.next_graph:
            self.next_graph = now+6
            s.refresh_graph()

    def save(self):
        self.session.save()
        self.session.publish()
        self.next_save = time.monotonic()+60
        self.dirty = False

    def pump(self):
        s, c = self.session, self.log
        frame = self.port.poll(.20 if c['adopted'] or self.port.peer or self.pending else 0.)
        now = time.monotonic()
        if frame is not None:
            self.step(frame)
        if self.pending and now-self.pending[3] >= (12 if self.pending[0]['protocol']==3 else 3):
            self.abandon()
        if not self.port.peer and self.owner:
            self.owner = None
            c.update(connected=False)
            s.publish()
        if not c['adopted'] and not self.pending and (not self.port.peer or s.state['playground'].get('request')):
            return False
        if self.dirty and c['adopted'] and not self.port.peer and not self.pending:
            self.save()
        elif now >= s.next_view:
            s.next_view = now+1
            s.publish()
        return True
