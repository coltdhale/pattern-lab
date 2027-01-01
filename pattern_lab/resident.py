"""Offline developmental session. No HTTP, tools or command interpretation here."""
import argparse
from contextlib import closing, contextmanager
import fcntl
import json
import math
from hashlib import sha256
import re
import os
from pathlib import Path
import random
import shutil
import signal
import subprocess
import sys
import time

from .isolation import (encoded, send, receive, read_length, send_length, MAX_MEMORY, MAX_REPORT, MAX_GRAPH,
                        MAX_JOURNAL)
from .purpose import check_purpose, context_sample
from .world import RoomWorld, RoomCondition
from .playground import Playground, create, room
from .library import Library
from . import body, farm, development_metrics
from .journal import MAX_SEGMENTS, rollover
from .checkpoint_store import SnapshotWriter, align, staging_file
from .expert_library import HEADS, PACKET_BYTES

HOME = Path('/data')
FEED = Path('/feed')
WAIT = 3.0
DEADLINE = 12
CHECKPOINT_DEADLINE = 120


def transfer_image(source, sink):
    """Forward one bounded SQLite frame without buffering the whole learner."""
    size = read_length(source, MAX_MEMORY)
    send_length(sink, size)
    left = size
    while left:
        part = source.read(min(left, 1024**2))
        if not part:
            raise EOFError('Short database frame')
        if left == size and not part.startswith(b'SQLite format 3\0'):
            raise ValueError('Invalid snapshot')
        sink.write(part)
        left -= len(part)
    if not size:
        raise ValueError('Empty snapshot')
    sink.flush()
    return size


@contextmanager
def deadline(seconds):
    def alarm(*_):
        raise TimeoutError('Learner missed its deadline')
    previous = signal.signal(signal.SIGALRM, alarm)
    signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)


def write(path, data, durable=False):
    temp = path.with_suffix('.new')
    with temp.open('wb') as f:
        f.write(data)
        if durable:
            f.flush()
            os.fsync(f.fileno())
    temp.replace(path)


def check_specialist_activity(result, menu):
    def number(x):
        return type(x) in (int, float) and math.isfinite(x)

    def valid_id(x):
        return type(x) is int and 0 < x < 2**53

    if 'mixture' not in result:
        raise ValueError('Specialist activity without a mixture')
    trial = result.get('routing_trial')
    fields = {'central','proposed','expert','source','probability','advantage','evidence','status','changed'}
    if (not isinstance(trial, dict) or set(trial) != fields
            or trial['status'] not in ('agree','pending','shadow','trial','withheld','trusted')
            or trial['source'] not in ('','reply','immediate','completion','recall','simulation','answer')
            or type(trial['changed']) is not bool
            or trial['changed'] != (trial['status'] in ('trial','trusted'))
            or trial['expert'] is not None and not valid_id(trial['expert'])
            or not all(number(trial[k]) for k in ('probability','advantage','evidence'))
            or not 0 <= trial['probability'] <= 1 or trial['evidence'] < 0
            or result['action'] != trial['proposed' if trial['changed'] else 'central']):
        raise ValueError('Invalid routing trial')
    for action in (trial['central'],trial['proposed']):
        if (not isinstance(action, str) or not action.isprintable() or len(action)>512
                or (action not in menu if menu else action != 'wait' and not action.startswith('say/'))):
            raise ValueError('Invalid routing alternative')
    signals = result.get('signal_forecasts')
    if (not isinstance(signals, list) or len(signals)>32
            or any(not isinstance(f,list) or len(f)!=6 or not valid_id(f[0])
                   or type(f[3]) is not bool or f[4] is not None and not valid_id(f[4])
                   or not all(number(f[j]) and 0 <= f[j] <= 1 for j in (1,2,5)) for f in signals)):
        raise ValueError('Invalid firing predictions')


def check_inquiry(result, menu):
    record = result['inquiry']
    def number(x):
        return type(x) in (int,float) and math.isfinite(x)
    if (not menu or 'reasoning' not in result or not isinstance(record,dict)
            or set(record)!={'cue','probability','blind','informed','answer'}
            or not all(number(record[k]) for k in ('blind','informed'))):
        raise ValueError('Invalid inquiry forecast')
    cue, probability = record['cue'], record['probability']
    if cue is None:
        if probability is not None or record['answer'] is None:
            raise ValueError('Missing inquiry')
    elif (not isinstance(cue,str) or not 1<=len(cue)<=256
          or not number(probability) or not 0<=probability<=1):
        raise ValueError('Invalid inquiry cue')
    answer = record['answer']
    if answer is None:
        return
    if (not isinstance(answer,dict) or
            set(answer)!={'origin','observed','before','after','baseline','estimate','share','adjustment'}
            or answer['origin'] is not None and
                (type(answer['origin']) is not int or not 0<answer['origin']<result['id'])
            or not isinstance(answer['observed'],str)
            or not re.fullmatch('yes|no|[0-9a-f]{64}',answer['observed'])
            or any(type(answer[k]) is not int or not 0<=answer[k]<len(menu) for k in ('before','after'))
            or any(not number(answer[k]) for k in ('baseline','estimate','share','adjustment'))
            or not 0<=answer['share']<=1
            or not math.isclose(answer['adjustment'],answer['share']*(answer['estimate']-answer['baseline']),
                                abs_tol=1e-9)):
        raise ValueError('Invalid inquiry answer')


def check_readings(result, menu, sensors):
    if 'reading_forecasts' in result:
        rows = result['reading_forecasts']
        if (not menu or 'study' not in result or not isinstance(rows, list) or len(rows) != 4
                or any(not isinstance(row, list) or not 1 <= len(row) <= 8
                       or len(row) != len(rows[0]) or sensors and len(row) != min(8, len(sensors))
                       for row in rows)
                or any(not isinstance(pair, list) or len(pair) != 2
                       or pair[0] not in ('still','mean','action','1','4','16')
                       or type(pair[1]) not in (float,int) or not 0 <= pair[1] <= 1
                       for row in rows for pair in row)):
            raise ValueError('Invalid sensory forecast')
    route = result.get('route', {})
    if not isinstance(route, dict):
        raise ValueError('Invalid route')
    if 'sensation' not in route:
        return
    info = route['sensation']
    if (not menu or not isinstance(info, dict) or set(info) != {
            'channel','cutoff','high','matched','advancing','trials','checked',
            'gain','operation','chance','alternative'}
            or not isinstance(info['operation'], str) or not info['operation'].isprintable()
            or not 0 < len(info['operation']) <= 512
            or info['alternative'] is not None and info['alternative'] not in menu
            or any(type(info[k]) is not int for k in ('channel','trials','checked'))
            or not 0 <= info['channel'] < (len(sensors) if sensors else 64)
            or not 3 <= info['checked'] <= info['trials'] < 2**53
            or any(type(info[k]) is not bool for k in ('high','matched','advancing'))
            or any(type(info[k]) not in (int,float) or not 0 <= info[k] <= 1
                   for k in ('cutoff','gain','chance'))
            or sensors and ((sensors[info['channel']] >= info['cutoff']) == info['high']) != info['matched']):
        raise ValueError('Invalid sensory condition')


def check_decision(result, menu, sensors=None):
    required = {'action','active','count','id','memory','reason','resources','rule',
                'score','skill','strategy','timing','votes'}
    if 'research' in result or 'purpose' in result:
        check_purpose(result, menu)
    optional = {'research','purpose','study','reading_forecasts','deliberation','anticipation','opportunity','intention','inquiry','mixture','reasoning','routing_trial','signal_forecasts'}
    if set(result) - optional not in (required, required | {'recall'}, required | {'recall','route'}):
        raise ValueError('Unrecognized worker message')
    if 'routing_trial' in result or 'signal_forecasts' in result:
        check_specialist_activity(result,menu)
    check_readings(result, menu, sensors)
    if 'study' in result:
        study = result['study']
        if (not menu or not isinstance(study, dict)
                or set(study) != {'status','origin','variants','steps','method','advantage','numeric',
                                  'activity','source','eligible','reachable','revised','reopened',
                                  'preference','evidence','prospective'}
                or study['status'] not in ('occupied','exploring','suspended','expired','proposed','continued',
                                           'attempted','reconsidered','deferred')
                or study['activity'] not in ('occupied','planning','investigating','exploring')
                or study['source'] not in ('assigned','pursuit','explore')
                or (study['source']=='assigned') != (study['activity']=='occupied')
                or type(study['reopened']) is not bool
                or any(type(study[k]) is not int for k in ('eligible','reachable','revised'))
                or not 0 <= study['revised'] <= study['reachable'] <= study['eligible'] <= 1024
                or type(study['preference']) not in (int,float) or not -1 <= study['preference'] <= 1
                or not isinstance(study['evidence'], dict) or len(study['evidence']) > 9
                or study['origin'] is not None and (type(study['origin']) is not int
                                                    or not 0 < study['origin'] < result['id'])
                or type(study['steps']) is not int or not 0 <= study['steps'] <= 16
                or type(study['variants']) is not int or not 0 <= study['variants'] <= 256
                or study['method'] not in ('none','action','visible','1','4','16','64')
                or type(study['advantage']) not in (int,float) or not 0 <= study['advantage'] <= 1
                or not isinstance(study['numeric'],list) or len(study['numeric']) > 8):
            raise ValueError('Invalid self-study forecast')
        future = study['prospective']
        if (not isinstance(future, dict)
                or set(future) != {'options','support','trust','future','gap','opened','lost','paths'}
                or type(future['options']) is not int or future['options'] != len(menu)
                or type(future['support']) is not int or not 0 <= future['support'] <= 512
                or not isinstance(future['paths'], dict) or set(future['paths']) - {'stay','away','return'}
                or any(type(v) not in (int,float) or not math.isfinite(v) or abs(v)>65
                       for v in [future[k] for k in ('trust','future','gap','opened','lost')] +
                                list(future['paths'].values()))):
            raise ValueError('Invalid continuation forecast')
        for key, values in study['evidence'].items():
            if (not re.fullmatch(r'(assigned|explore|pursuit)/(recent|distant|transfer)', key)
                    or not isinstance(values, list) or len(values) != 3
                    or any(type(v) not in (int,float) or not math.isfinite(v) for v in values)
                    or values[0] <= 0 or any(abs(v)>1.000001 for v in values[1:])):
                raise ValueError('Invalid study comparison')
        for field in study['numeric']:
            if (not isinstance(field, list) or len(field) != 3
                    or type(field[0]) is not int or not 0 <= field[0] < 8
                    or any(type(x) not in (int,float) or not math.isfinite(x) for x in field[1:])
                    or not 0 < field[2] <= 1.000001):
                raise ValueError('Invalid effect forecast')
    if 'deliberation' in result:
        info = result['deliberation']
        if (not menu or not isinstance(info, dict)
                or set(info) != {'task','span','depth','routes','length','adjustment','seen','changed','repeat'}
                or not isinstance(info['task'],str) or not re.fullmatch('[a-f0-9]{12}',info['task'])
                or any(type(info[k]) is not int or info[k]<0
                       for k in ('span','depth','routes','length','seen','changed'))
                or info['span'] not in (0,2,8,24,64) or info['depth']>64
                or info['length']>8 or info['routes']>len(menu) or info['changed']>info['seen']
                or any(type(info[k]) not in (int,float) for k in ('adjustment','repeat'))
                or not -.51<=info['adjustment']<=.16 or not 0<=info['repeat']<=1):
            raise ValueError('Invalid planning advice')
    if 'inquiry' in result:
        check_inquiry(result,menu)
    if 'intention' in result:
        plan = result['intention']
        counts = ('remaining','age','alternatives','depth')
        if (not isinstance(plan,dict) or not menu
                or set(plan) != {'action','followed','status','option','confidence','progress','bonus',*counts}
                or plan['action'] not in menu or type(plan['followed']) is not bool
                or plan['followed'] != (plan['action']==result['action'])
                or plan['status'] not in ('started','continued','replanned','resumed','interrupted')
                or plan['option'] is not None and (type(plan['option']) is not int or plan['option']<1)
                or plan['progress'] is not None and type(plan['progress']) is not bool
                or any(type(plan[k]) is not int or plan[k]<0 for k in counts)
                or any(type(plan[k]) not in (int,float) or not 0<=plan[k]<=1 for k in ('confidence','bonus'))):
            raise ValueError('Invalid intention')
    if 'reasoning' in result:
        reasoning = result['reasoning']
        fields = {'state','entropy','unknown','surprised','accounts','leaders','horizon','budget',
                  'disagreement','information','change','expected','alternative','changed'}
        fields.update(('alternatives','weights','associations'))
        if (not isinstance(reasoning,dict) or set(reasoning) != fields or 'mixture' not in result
                or type(reasoning['state']) is not int or not 0 <= reasoning['unknown'] <= 1
                or len(reasoning['leaders']) > 4 or len(encoded(reasoning)) > 2048
                or len(reasoning['alternatives']) > 5
                or any(len(row)!=5 or type(row[0]) is not int or not 0 <= row[0] < len(result['votes'])
                       or not all(type(n) in (int,float) for n in row[1:]) for row in reasoning['alternatives'])):
            raise ValueError('Invalid reasoning summary')
    if 'mixture' in result:
        if not isinstance(result['mixture'], dict) or set(result['mixture']) - set(HEADS):
            raise ValueError('Unexpected specialist output')
        for value in result['mixture'].values():
            if (not isinstance(value, dict) or set(value) != {'base','combined','votes'}
                    or type(value['base']) not in (int,float) or type(value['combined']) not in (int,float)
                    or not isinstance(value['votes'], list) or len(value['votes']) > 32
                    or any(not isinstance(v,list) or len(v)!=2 or type(v[0]) is not int or v[0]<1
                           or type(v[1]) not in (float,int) or not 0 <= v[1] <= 1 for v in value['votes'])):
                raise ValueError('Malformed specialist forecast')
    if 'recall' in result and (not isinstance(result['recall'], list) or len(result['recall']) > 4):
        raise ValueError('Invalid recall sample')
    if 'opportunity' in result:
        tip = result['opportunity']
        if (not isinstance(tip, dict) or not menu or tip.get('first') not in menu
                or 'recall' not in result or 'route' in result
                or set(tip) - {'experiment'} != {'first','option','hops','trials','bonus','followed'}
                or not isinstance(tip['option'], str) or not tip['option'].isprintable()
                or not 0 < len(tip['option']) <= 512
                or type(tip['trials']) is not int or tip['trials'] < 0
                or type(tip['hops']) is not int or not 1 <= tip['hops'] <= 65
                or type(tip['bonus']) not in (float, int)
                or type(tip.get('followed')) is not bool or tip['followed'] != (tip['first']==result['action'])
                or not 0 < tip['bonus'] <= 1):
            raise ValueError('Invalid exploration evidence')
        if 'experiment' in tip:
            experiment = tip['experiment']
            if (not isinstance(experiment, dict)
                    or set(experiment) != {'channel','cutoff','high','compared','checked'}
                    or any(type(experiment[k]) is not int for k in ('channel','compared','checked'))
                    or not 0 <= experiment['channel'] < (len(sensors) if sensors else 64)
                    or type(experiment['high']) is not bool
                    or type(experiment['cutoff']) not in (int,float) or not 0 <= experiment['cutoff'] <= 1
                    or not 16 <= experiment['compared'] <= 256 or experiment['checked'] < 3
                    or tip['trials'] * 2 >= experiment['compared']):
                raise ValueError('Invalid experimental comparison')
    action = result['action']
    if not isinstance(action, str) or not action.isprintable() or len(action) > 512:
        raise ValueError('Invalid action')
    if menu:
        if action not in menu or result['reason'] != 'acted' or set(result['votes']) != set(menu):
            raise ValueError('Action outside simulated controls')
    elif action != 'wait' and not (action.startswith('say/') and result['reason']=='emitted'):
        raise ValueError('Unauthorized action')
    if not isinstance(result['active'], list) or len(result['active']) > 100:
        raise ValueError('Invalid activity sample')
    encoded(result)  # reject NaN/Infinity before publication
    return action


class WorkerFailure(RuntimeError):
    def __init__(self, result):
        # Keep only a bounded type and code locations. Never persist a raw
        # exception message or learner-controlled paths in the public feed.
        kind = result['worker_error']
        self.kind = kind if isinstance(kind, str) and re.fullmatch(r'[A-Za-z0-9_]{1,80}', kind) else 'Error'
        self.frames = []
        frames = result.get('frames')
        for frame in frames[-8:] if isinstance(frames, list) else ():
            if (isinstance(frame, list) and len(frame) == 2 and isinstance(frame[0], str)
                    and re.fullmatch(r'[A-Za-z0-9_]{1,80}\.py', frame[0])
                    and type(frame[1]) is int and 0 < frame[1] < 10**7):
                self.frames.append(frame)
        super().__init__('Confined worker failed: ' + self.kind + ' ' + ascii(self.frames))


def worker_reply(payload):
    result = json.loads(payload)
    if isinstance(result, dict) and 'worker_error' in result:
        raise WorkerFailure(result)
    return result


class Worker:
    def __init__(self, snapshot, variant="reference", *, discover=False, mixture='off', offer_seed=None):
        flags = ['--discover'] if discover else []
        self.offer_status = 'unchanged'
        if offer_seed is not None:
            if snapshot is None or not 0<len(offer_seed)<=131072:
                raise ValueError('Invalid seed for restored offer model')
            flags.append('--offer-seed')
        if mixture not in ('off', 'active', 'shadow'):
            raise ValueError('Unknown mixture mode')
        if mixture != 'off':
            flags.append('--mixture=' + mixture)
        if snapshot is None:
            flags.append('--blank')
        self.child = subprocess.Popen(
            [sys.executable, '-B', '-m', 'pattern_lab.resident_worker', variant, *flags],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            close_fds=True, env={'PYTHONUNBUFFERED':'1', 'PYTHONDONTWRITEBYTECODE':'1'})
        try:
            with deadline(CHECKPOINT_DEADLINE):
                if receive(self.child.stdout, 32) != b'ready':
                    raise RuntimeError('Sandbox did not start')
                if hasattr(snapshot, 'read'):
                    transfer_image(snapshot, self.child.stdin)
                else:
                    send(self.child.stdin, b'' if snapshot is None else snapshot)
                if offer_seed is not None:
                    send(self.child.stdin,offer_seed)
                self.initial = worker_reply(receive(self.child.stdout, 4096))
                if offer_seed is not None:
                    self.offer_status = self.initial.pop('offer_status')
                    if self.offer_status not in ('installed','preserved','extended'):
                        raise ValueError('Invalid offer seed receipt')
        except BaseException:
            self.close()
            raise

    def save_to(self, file):
        with deadline(CHECKPOINT_DEADLINE):
            send(self.child.stdin, encoded(dict(op='save')))
            return transfer_image(self.child.stdout, file)

    def call(self, op, **parameters):
        with deadline(CHECKPOINT_DEADLINE if op == 'save' else DEADLINE):
            send(self.child.stdin, encoded(dict(op=op, **parameters)))
            if op == 'save':
                data = receive(self.child.stdout, MAX_MEMORY)
                if not data.startswith(b'SQLite format 3\0'):
                    raise ValueError('Invalid snapshot')
                return data
            limit = MAX_GRAPH if op == 'graph' else PACKET_BYTES if op in ('teach','explain') else 32768
            result = worker_reply(receive(self.child.stdout, limit))
            if op == 'rate' and result is not True:
                raise ValueError('Unexpected feedback response')
            return result

    def close(self):
        if self.child.poll() is None:
            self.child.kill()
        self.child.wait()
        self.child.stdin.close()
        self.child.stdout.close()


def initial_state():
    return dict(version=1, born=time.time(), active=0., cycle=0, events=0, saved=None,
                history=[], recent=[], scores={}, room=None, timing=None, review=None,
                baseline=None, created=0, removed=0)


def blank(variant, garden_body=None, load_seed=0, recall_mode=None):
    """Create a new resident only on an unused volume, without opening a seed."""
    if any(p.name != 'owner' for p in HOME.iterdir()):
        raise FileExistsError('Blank start requires an empty lifetime volume')
    if variant not in ('relational', 'delayed-relational'):
        raise ValueError('Choose the main or farm planner')
    worker = Worker(None, variant, discover=True)
    try:
        initial = worker.initial
        definitions = worker.call('graph')['total']
        if definitions or any(initial[k] for k in initial if k != 'bytes'):
            raise ValueError('Expected zero learned state')
        image = worker.call('save')
    finally:
        worker.close()
    state = initial_state()
    world = dict(create(), epoch=0., discoveries=0)
    if variant == 'delayed-relational':
        farm.install(world, 0.)
        state['with_farm'] = True
    if garden_body:
        if variant != 'relational':
            raise ValueError('Blank garden requires the relational learner')
        farm.install(world, 0.)
        world['farm']['observed_only'] = True
        state['with_farm'] = True
        body.garden(world, 0., garden_body, load_seed)
    if recall_mode:
        state['recall_mode'] = recall_mode
    state.update(variant=variant, playground=world, room_number=0, saved=state['born'],
                 discovery=dict(forecasts=0, agreements=0, opportunities=0, explored=0,
                                first={}, initial_definitions=definitions, initial_decisions=initial['decisions']))
    checkpoint(state, image)
    journal(dict(topic='Blank start', at=state['born'], variant=variant, definitions=definitions,
                 decisions=initial['decisions']))


def checkpoint(state, image, *, incremental=False, metrics=None):
    # Metadata and learner always refer to the same completed cycle.
    path = HOME / 'current.kev'
    previous = HOME / 'previous.kev'
    spare = HOME / 'retired'
    temp = HOME / 'staging'
    meta = encoded(state)
    if len(meta)>MAX_REPORT:
        raise ValueError('Oversize checkpoint metadata')
    try:
        with staging_file(temp, spare) as file:
            f = SnapshotWriter(file)
            send(f, align(meta) if incremental else meta)
            if hasattr(image, 'save_to'):
                size = image.save_to(f)
            else:
                if len(image)>MAX_MEMORY:
                    raise ValueError('Oversize database')
                send(f, image)
                size = len(image)
            f.finish()
    except BaseException:
        temp.unlink(missing_ok=True)
        raise
    if path.exists():
        if incremental and previous.exists():
            os.link(previous, spare)
        link = HOME / 'prior'
        link.unlink(missing_ok=True)
        os.link(path, link)
        link.replace(previous)
    temp.replace(path)
    fd = os.open(HOME, os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    if metrics is not None:
        metrics.update(size=path.stat().st_size, written=f.written, reused=bool(f.existing))
    return size


def read_metadata(f):
    state = json.loads(receive(f, MAX_REPORT))
    if state['version'] != 1:
        raise ValueError('Unsupported memory version')
    return state


def read_checkpoint(f):
    return read_metadata(f), receive(f, MAX_MEMORY)


def restore():
    with (HOME / 'current.kev').open('rb') as f:
        return read_checkpoint(f)


class ParentImage:
    """Authenticate the complete source frame before promoting the staged fork."""
    def __init__(self, stream, digest):
        self.stream = stream
        self.expected = digest
        self.hash = sha256()

    def read(self, size):
        chunk = self.stream.read(size)
        self.hash.update(chunk)
        return chunk

    def save_to(self, sink):
        size = transfer_image(self, sink)
        self.finish()
        return size

    def finish(self):
        if self.stream.read(1) or self.hash.hexdigest() != self.expected:
            raise ValueError('Invalid parent digest')


def collect_teachers(teachers, method, skills):
    if len(teachers)>16 or not 1<=skills<=128:
        raise ValueError('Invalid teaching budget')
    packets = []
    for index, teacher in enumerate(teachers):
        if (set(teacher) != {'name','digest','ident'} or
                not re.fullmatch('[a-z0-9][a-z0-9-]{0,39}',teacher['name']) or
                not re.fullmatch('[a-f0-9]{64}',teacher['digest']) or
                teacher['ident'] is not None and not 0 < teacher['ident'] < 2**63):
            raise ValueError('Invalid teacher')
        with Path(f'/teachers/{index}.kev').open('rb') as source:
            image = ParentImage(source, teacher['digest'])
            state = read_metadata(image)
            with closing(Worker(image, state.get('variant','reference'),
                                discover='discovery' in state, mixture='shadow')) as donor:
                image.finish()
                packet = donor.call('teach', ident=teacher['ident'], method=method, limit=skills)
                if not packet.get('records'):
                    raise ValueError('No portable skills from ' + teacher['name'])
                packets.append((teacher,packet))
    return packets


def fork(source, parent, digest, variant=None, farm_world=False, teachers=(), teaching='both', skills=16,
         garden_body=None, load_seed=0, recall_mode=None):
    if any(p.name != 'owner' for p in HOME.iterdir()):
        raise FileExistsError('A fork needs an empty lifetime volume')
    if not parent or not re.fullmatch('[a-z0-9][a-z0-9-]{0,39}', parent):
        raise ValueError('Invalid parent name')
    image = ParentImage(source, digest)
    state = read_metadata(image)
    if variant in ('delayed', 'delayed-relational'):
        state['with_farm'] = True
    if variant is not None:
        if variant not in ('context','elapsed','adaptive','delayed','delayed-relational','recall','prospective','intent','masked','relational','withheld') or state.get('variant',variant) != variant:
            raise ValueError('Start each experiment from the same unmodified parent')
        state['variant'] = variant
    if farm_world:
        if state.get('variant') != 'relational' or state.get('with_farm'):
            raise ValueError('An observed farm requires a main relational parent')
        world = state['playground']
        farm.install(world, state['active'] - world['epoch'])
        world['farm']['observed_only'] = True
        state['with_farm'] = True
    entry = dict(parent=parent, digest=digest, events=state['events'], at=time.time())
    if garden_body:
        world = state['playground']
        body.garden(world, state['active'] - world['epoch'], garden_body, load_seed)
        entry.update(garden_body=garden_body, load_seed=load_seed)
    if recall_mode:
        if recall_mode not in ('active', 'shadow', 'off'):
            raise ValueError('Invalid recall mode')
        entry['recall_mode'] = state['recall_mode'] = recall_mode
        state['playground'].pop('delayed', None)
        state['playground'].pop('study', None)
        state['playground'].pop('yield_forecast', None)
    state.setdefault('lineage', []).append(entry)
    # A fork begins its own prospective measurement window. Historical
    # scores and the parent's archived window remain available separately.
    state.pop('learning', None)
    for key in ('reading_forecasts', 'sensation', 'experiment'):
        state.get('playground', {}).pop(key, None)
    if farm_world or teachers:
        state.setdefault('mixture_mode','active')
        state.pop('specialists', None)
        entry['observed_farm'] = farm_world
    if teachers:
        packets = collect_teachers(teachers, teaching, skills)
        entry['teachers'] = []
        with closing(Worker(image, state.get('variant','reference'),
                            discover='discovery' in state, mixture='shadow')) as recipient:
            image.finish()
            for teacher, packet in packets:
                result = recipient.call('learn', packet=packet, origin=teacher['digest'])
                entry['teachers'].append(dict(teacher, method=teaching, **result))
            checkpoint(state, recipient)
    else:
        checkpoint(state, image)
    journal(dict(topic='Fork', **entry))


def journal(event):
    with (HOME / 'actions.jsonl').open('ab') as out:
        out.write(encoded(event) + b'\n')
        out.flush()
        os.fsync(out.fileno())


class Residence:
    """The evaluator presents observations. It never sends labels before action."""
    def __init__(self, state, worker, speed=1.):
        if not 0 < speed <= 16:
            raise ValueError('Expected a finite simulation speed in (0, 16]')
        self.speed = speed
        self.step_clock = state.get('clock') == 'step'
        self.next_view = self.next_summary = 0.
        self.state, self.worker = state, worker
        self.started = time.monotonic()
        self.pace_anchor = None
        self.next_step = self.started
        self.offset = state['active']
        self.stopping = False
        self.known = None
        self.revision = 0
        self.count = worker.initial
        self.last_graph = None
        self.journal_segments = 0
        self.storage = {}

    def stop(self, *_):
        self.stopping = True

    def active(self):
        if self.step_clock:
            return self.offset
        return self.offset + (time.monotonic() - self.started) * self.speed

    def publish(self, status='running'):
        if status == 'running':
            self.state['active'] = round(self.active(), 6)
        record = dict(self.state, status=status, updated=time.time(), count=self.count, speed=self.speed,
                      revision=self.revision, network=self.network,
                      storage=self.storage,
                      limits=dict(database=MAX_MEMORY, graph=MAX_GRAPH, journal=MAX_JOURNAL,
                                  journal_segments=self.journal_segments),
                      graph_bytes=len(self.last_graph or b''))
        record.pop('wiring', None)
        record['build'] = os.environ.get('KEV_BUILD', 'unknown')
        if 'learning' in record:
            record['learning'] = dict(record['learning'])
            record['learning'].pop('pending_readings', None)
        write(FEED/'live.json', encoded(record))

    def refresh_graph(self):
        graph = self.worker.call('graph', compact=True)
        keys = {k for k, n in graph['nodes'].items() if n['kind'] != 'Input'}
        if len(keys) != graph.get('visible', graph['total']):
            raise ValueError('Network projection does not match its count')
        if self.known is not None:
            if 'visible' in graph or 'visible' in self.network:
                delta = graph['total'] - self.network['total']
                self.state['created'] += max(0, delta)
                self.state['removed'] += max(0, -delta)
            else:
                self.state['created'] += len(keys - self.known)
                self.state['removed'] += len(self.known - keys)
        self.known = keys
        self.network = {k:v for k,v in graph.items() if k != 'nodes'}
        if self.state['baseline'] is None:
            self.state['baseline'] = graph['total']
        payload = encoded(graph)
        if payload != self.last_graph:
            self.revision = time.time_ns() // 1000
            write(FEED/'network.json', encoded(dict(graph, revision=self.revision)))
            self.last_graph = payload
        series = self.state['history']
        point = [round(time.time()), graph['total'], graph['edges'], self.count['decisions']]
        if not series or series[-1][1:3] != point[1:3] or point[0] - series[-1][0] >= 60:
            series.append(point)
            if len(series) > 360:
                series[:240] = series[:240:2]

    def wait(self, delay):
        # At accelerated speeds include processing in the time between
        # observations. A slow step never creates a backlog of catch-up steps.
        start = self.pace_anchor if self.pace_anchor is not None else time.monotonic()
        self.pace_anchor = None
        until = start + delay / self.speed
        if delay > 0 and not self.stopping and self.state.get('mixture_mode') in ('active','shadow'):
            # One extra unit of quiet work within an existing wait. Never act
            # through this channel or advance the simulated world for a dream.
            started = time.monotonic()
            self.worker.call('consolidate')
            development_metrics.replay_cost(self.state, time.monotonic()-started)
        if self.step_clock:
            # Keep the intended observation interval even on an overloaded
            # host. Extra CPU or storage latency never ages the body.
            self.offset += max(0., delay)
            # Account for short checkpoint pauses in the pacing budget.
            # Bound any catch-up after a long save or a slow decision.
            self.next_step = max(self.next_step + max(0.,delay)/self.speed, time.monotonic()-.5)
            until = self.next_step
        while not self.stopping and time.monotonic() < until:
            if self.worker.child.poll() is not None:
                raise RuntimeError('Learner exited during rest')
            time.sleep(min(.25, max(0, until - time.monotonic())))

    def observe(self, topic, inputs, describe, evaluate=None):
        if self.speed > 1:
            self.pace_anchor = time.monotonic()
        stamp = [self.active(), time.time()]
        before = (context_sample(self.state['playground']) if topic == 'Playground'
                  and self.state.get('research_mode', 'off') != 'off' else None)
        development_metrics.meter(self.state)
        started = time.monotonic()
        result = self.worker.call('observe', input=inputs, stamp=stamp,
                                  body_mode=os.environ.get('KEV_EMBODIMENT','active') if topic=='Village' else 'off',
                                  recall_mode=self.state.get('recall_mode', 'off'),
                                  senses=self.state.get('senses', 'off'),
                                  research=self.state.get('research_mode', 'off'))
        latency = time.monotonic()-started
        action = check_decision(result, inputs.get('actions'), inputs.get('sensors'))
        if 'reasoning' in result:
            # JSON consumers can reorder numeric-looking action keys.
            actions = list(result['votes'])
            answer = result.get('inquiry',{}).get('answer')
            if answer:
                for key in ('before','after'):
                    answer[key] = actions[answer[key]]
            rows = result['reasoning']['alternatives']
            result['reasoning']['alternatives'] = [[actions[i],*forecast] for i,*forecast in rows]
        self.count = result.pop('count')
        self.state['events'] += 1
        event = dict(number=self.state['events'], at=stamp[1], topic=topic,
                     input=describe, **result)
        if evaluate:
            reward, done, success, detail = evaluate(action)
            if topic == 'Playground':
                physical = self.state['playground'].get('body')
                if self.state.get('recall_mode', 'off') != 'off':
                    event['delayed'] = self.state['playground']['delayed']
                    self.state['playground']['study'] = result['study']
                if physical and physical.get('mode') == 'garden':
                    self.state['playground']['readings'] = inputs['sensors'][3:]
                    event['physical'] = {key: physical[key] for key in
                        ('energy','digestive','servings','attempts','delayed','completed')}
                event.update(effect=self.state['playground']['effect'],
                             forecast=self.state['playground']['forecast'],
                             goal=inputs.get('goal'),
                             encounters=self.state['playground']['encounters'])
            elif reward is not None:
                self.worker.call('rate', result=[reward, done, success])
                # A lesson is graded without ending the question/answer pair.
                if topic in ('Lesson', 'Chat'):
                    success = reward > 0
            event.update(reward=reward, success=success, detail=detail)
            if success is not None:
                exercise = 'Delivery' if topic == 'Playground' else topic
                scores = self.state['scores'].setdefault(exercise, dict(wins=0, trials=0, recent=[]))
                scores['wins'] += int(success)
                scores['trials'] += 1
                scores['recent'] = (scores['recent'] + [int(success)])[-100:]
        counters = self.state.get('discovery') or self.state.get('promotion')
        if topic == 'Playground' and counters:
            forecast = result.get('route', {}).get('estimate') is not None
            if forecast:
                counters['forecasts'] += 1
                counters['agreements'] += int(result['route']['followed'])
            if 'discovery' in self.state:
                if 'opportunity' in result:
                    counters['opportunities'] += 1
                    counters['explored'] += int(result['opportunity']['followed'])
                for key, happened in [('recall', result.get('recall')), ('success', event.get('success')),
                                      ('forecast', forecast), ('contrast', result.get('route', {}).get('contrast'))]:
                    if happened:
                        counters['first'].setdefault(key, self.state['playground']['steps'])
        if self.state.get('mixture_mode') in ('active','shadow'):
            started = time.monotonic()
            summary = not self.step_clock or started >= self.next_summary
            idle = self.worker.call('consolidate', summary=summary)
            if summary:
                self.next_summary = started + .75
            development_metrics.replay_cost(self.state, time.monotonic()-started)
            if summary:
                self.state['specialists'] = idle['summary']
            if idle['created']:
                event['discovered_specialist'] = idle['created']
        development_metrics.record(self.state, event, inputs, latency)
        if before is not None:
            event['audit'] = dict(before=before, after=context_sample(self.state['playground']),
                                  decision_ms=round(1000*latency,3))
        self.report(event, inputs)
        return event

    def report(self, event, inputs):
        journal(dict(event, observation=inputs))
        # Evaluator-only state stays in the private durable journal.
        event.pop('audit', None)
        self.state['recent'] = (self.state['recent'] + [event])[-36:]
        if event['topic'] == 'Village':
            # Publish on the bridge cadence after sending the command.
            return
        now = time.monotonic()
        if not self.step_clock or now >= self.next_view:
            self.next_view = now + .5
            self.refresh_graph()
            self.publish()

    def room(self, rng):
        world = RoomWorld(width=7, mode='movement')
        world.cues = ('corner', 'cross')
        condition = RoomCondition(rng.randrange(2), rng.randrange(2), rng.randrange(1,6))
        frames = world.reset(condition=condition)
        goal = world.cues[condition.target]
        view = self.state['room'] = dict(
            round=self.state.get('room_number', self.state['cycle'])+1, width=world.width, goal=goal,
            left=world.cues[condition.target ^ condition.target_side],
            right=world.cues[1 ^ condition.target ^ condition.target_side],
            path=[world.position], success=None, steps=0, limit=world.max_steps)

        self.state['room_number'] = view['round']

        def move(action):
            nonlocal frames
            transition = world.step(action)
            frames = transition.frames
            passed = transition.success if transition.done else None
            view.update(steps=world.steps, success=passed, action=action)
            view['path'].append(world.position)
            detail = f"Position {world.position+1} of {world.width}"
            if transition.done:
                detail = 'Reached the requested mark' if passed else (
                    'Touched elsewhere' if action=='touch' else 'Time ran out')
            return transition.reward, transition.done, passed, detail

        while not world.done and not self.stopping:
            scene = frames[-1]
            inputs = dict(stream='room', goal='movement', text=frames[0].text, image=scene.image,
                          sensors=list(scene.sensors), actions=list(world.actions), reset_context=world.steps==0)
            cue = f'Touch the {goal} · ' if not world.steps else ''
            self.observe('Room', inputs, f'{cue}Position {world.position+1}', move)
            self.wait(WAIT)

    def pulse(self, rng):
        # The two possible observations and menus are identical across trials.
        # Only the physical delay differs. The learner has to discover the mapping.
        delay = rng.choice((1.35, 5.25))
        self.state['timing'] = dict(start=time.time(), interval=None)
        # Real sessions include decision latency. A virtual session advances
        # only through wait(), so host load cannot shorten its pulse.
        onset = self.active()
        self.observe('Timing', dict(stream='pulse', goal='interval', sensors=[1.],
                             actions=['watch'], reset_context=True), 'First pulse',
                             lambda _: (0., False, None, 'Waiting for the second pulse'))
        self.pace_anchor = None  # pulse explicitly subtracts its processing time
        self.wait(delay - (self.active() - onset))
        if self.stopping:
            return

        def check(action):
            target = 'amber' if delay < 2 else 'blue'
            passed = target == action
            self.state['timing'].update(answer=target, choice=action, success=passed)
            return (1. if passed else -1.), True, passed, f'Expected {target}'

        event = self.observe('Timing', dict(stream='pulse', goal='interval', sensors=[1.],
                             actions=['amber','blue']), 'Second pulse', check)
        self.state['timing'].update(interval=event['timing']['gap'], expected=event['timing']['expected'])
        self.publish()
        self.wait(WAIT)

    def lesson(self, rng):
        # Teaching worlds only. The separate assessment bank is never read.
        name = rng.choice('Ali Theo Remy Kit Nia Dara Luka Zoe Luis Isha Bea Hal Noa Elin Ada Mina'.split())
        item, place = rng.choice(self.assignments)
        phrases = [(f'Where is {name} heading?', place),
                   (f'Which city will {name} reach?', place),
                   (f'Give {name} directions.', f'{name} should go to {place} with the {item}.'),
                   (f'What is {name} carrying?', f'{name} has the {item}.'),
                   (f'Where will {name} end up?', place)]
        question, target = rng.choice(phrases)

        def grade(action):
            passed = action == 'say/'+target
            return (1. if passed else -1.), None, None, ('Exact match' if passed else 'Example follows')

        for i, line in enumerate([f'{name} carries the {item}.', question, target]):
            if self.stopping:
                return
            self.observe('Lesson', dict(stream='session', text=line, reset_context=i<2),
                         line, grade if i==1 else None)
            self.wait(WAIT)

    def review(self):
        result = self.worker.call('review')
        if (set(result) != {'pairs','alternative','recurring'} or type(result['pairs']) is not int
                or not 0 <= result['pairs'] <= 2 or type(result['recurring']) is not int
                or not 0 <= result['recurring'] <= min(1, result['pairs'])):
            raise ValueError('Invalid review')
        self.state['review'] = result
        event = dict(at=time.time(), topic='Review', input='Replay a past experience',
                     action='review', detail=f"{result['pairs']} new pathway proposals · "
                     f"{result['recurring']} from repeated observations", active=[])
        self.report(event, None)

    def conversation(self, name):
        # The other character knows its own inventory. Its question and the
        # independent grading stay outside the learner's action planner.
        s = self.state['playground']
        item = s['inhabitants'][name]['item']
        fact = f'{name} carries the {item}.'
        question = f'What is {name} carrying?'
        self.observe('Chat', dict(stream='session', text=fact, reset_context=True), fact)
        self.wait(1.5)
        if self.stopping:
            return

        def listen(action):
            exact = action == f'say/{name} has the {item}.'
            s['last_chat'] = dict(name=name, question=question, answer=action.removeprefix('say/'),
                                  exact=exact, step=s['steps'])
            detail = 'Recognized the item' if exact else 'No exact answer'
            return (1. if exact else -1.), None, None, detail

        self.observe('Chat', dict(stream='session', text=question, reset_context=True), question, listen)
        self.wait(WAIT)

    def explore(self, world):
        s = world.s
        world.advance(self.active() - s['epoch'])
        inputs = world.observation(extended=self.state.get('senses', 'off') != 'off')
        experiment = self.state.get('variant') in ('context', 'elapsed', 'adaptive', 'delayed', 'delayed-relational')
        if experiment and s.get('request'):
            inputs['symbols'].append('remaining/'+str(s['request']['due']-s['steps']))
        name = world.company()
        place = f"{room(s['tile'])} · tile {s['tile']+1}"
        if world.at_hand():
            place += ' · ' + world.at_hand()
        if name:
            place += ' · near ' + name

        def result(action):
            effect = world.act(action)
            task = 'goal' in inputs
            feedback = self.worker.call('experience', effect=effect, task=task, success=s['delivery'],
                                        consequence=world.consequence)
            if self.state.get('recall_mode', 'off') != 'off':
                delayed = feedback['delayed']
                if (not isinstance(delayed, dict) or len(encoded(delayed)) > 1024
                        or delayed.get('mode') != self.state['recall_mode']
                        or set(delayed) != {'mode','available','confirmed','recalled','horizons','objective'}
                        or delayed['objective'] not in ('idle','attempted','expired','continued','started',
                                                       'interrupted','reconsidered')
                        or any(type(delayed[k]) is not int or delayed[k] < 0
                               for k in ('available','confirmed','recalled'))
                        or not isinstance(delayed['horizons'], list) or len(delayed['horizons']) > 4):
                    raise ValueError('Invalid delayed recall report')
                for row in delayed['horizons']:
                    if (set(row) != {'steps','comparisons','gain','persistence'}
                            or row['steps'] not in (1,4,16,64)
                            or type(row['comparisons']) is not int or row['comparisons'] < 1
                            or any(type(row[k]) not in (int,float) or not -1<=row[k]<=1
                                   for k in ('gain','persistence'))):
                        raise ValueError('Invalid delayed comparison')
                s['delayed'] = delayed
            reward, encounters = feedback['reward'], feedback['encounters']
            if (type(reward) not in (int, float) or not -1 <= reward <= 1 or
                    type(encounters) is not int or not 0 <= encounters <= s['steps']):
                raise ValueError('Invalid exploration feedback')
            if experiment:
                s['controller'] = feedback['controller']
            forecast = feedback['forecast']
            if (forecast['correct'] is not None and type(forecast['correct']) is not bool
                    or not 0 <= forecast['progress'] <= 1):
                raise ValueError('Invalid forecast')
            s.update(effect=effect, encounters=encounters, novelty=None if task else reward, forecast=forecast)
            if forecast['correct'] is not None:
                s['forecasts'] = s.get('forecasts', 0) + 1
                s['hits'] = s.get('hits', 0) + int(forecast['correct'])
            if encounters == 1:
                s['discoveries'] += 1
            return reward, s['delivery'] is not None if task else None, s['delivery'], s['detail']

        event = self.observe('Playground', inputs, place, result)
        if s['effect'] and s['effect'][0] == 'reading':
            # Complete the observation before honoring a pending clean stop.
            page = s['library']['excerpt']
            stream = 'book/'+s['library']['current'] if experiment else 'session'
            self.observe('Library', dict(stream=stream, text=page,
                                         reset_context=not experiment or event['action']!='next page'), page)
        self.wait(2.)
        if self.stopping:
            return
        action = event['action']
        rng = random.Random(9047+s['steps'])
        if action == 'talk':
            self.conversation(name)
        elif action == 'review':
            self.review()
            self.wait(1.5)
        elif action == 'practice':
            self.room(rng)
        elif action == 'listen':
            self.pulse(rng)
        elif action == 'read':
            self.lesson(rng)

    def save(self):
        # The body and delayed predictions use simulated awake time. Disk
        # speed must not change digestion or turn a save into a long rest.
        started = time.monotonic()
        self.state.update(saved=time.time(), active=self.active())
        self.count['bytes'] = checkpoint(self.state, self.worker, incremental=True, metrics=self.storage)
        rollover(HOME, self.state, self.journal_segments)
        duration = time.monotonic() - started
        self.started += duration
        log = HOME/'actions.jsonl'
        self.storage.update(seconds=round(duration, 3),
                            journal=log.stat().st_size if log.exists() else 0,
                            segments=len(list(HOME.glob('actions-*.jsonl'))))

    def run(self):
        self.assignments = []
        for line in Path('examples/lessons/english-01.txt').read_text().splitlines():
            if ' goes to ' in line:
                a, b = line.split(' goes to ')
                self.assignments.append((a.removeprefix('The '), b.rstrip('.')))
        if 'playground' not in self.state:
            self.state['playground'] = dict(create(), epoch=self.active(), discoveries=0)
            self.state['room_number'] = self.state['cycle']
        if self.state.get('with_farm') and not self.state.get('village', {}).get('adopted'):
            farm.install(self.state['playground'], self.active()-self.state['playground']['epoch'])
        village = None
        if os.environ.get('KEV_VILLAGE'):
            from .village import Village
            village = Village(self, os.environ['KEV_VILLAGE'])
        adopted = self.state.get('village', {}).get('adopted')
        if adopted and not village:
            raise RuntimeError('Unity body requires its local bridge mount')
        world = None if adopted else Playground(self.state['playground'], Library())
        self.refresh_graph()
        self.publish()
        self.next_step = time.monotonic()
        while not self.stopping:
            reserve = 2*1024**3 + self.count.get('bytes',0)
            if shutil.disk_usage(HOME).free < reserve or (HOME/'actions.jsonl').stat().st_size > MAX_JOURNAL:
                raise RuntimeError('Storage reserve reached')
            if village and village.pump():
                continue
            self.explore(world)
            self.state['cycle'] += 1
            if not self.stopping and (world.s['steps'] % 12 == 0 or world.s['action'] in
                                      ('listen', 'practice', 'read', 'talk')):
                self.save()
                self.publish()
        if village:
            village.close()
            self.state['village']['connected'] = False
        if self.step_clock:
            self.refresh_graph()
        self.save()
        self.publish('stopped')


def supervise():
    speed = float(os.environ.get('KEV_SPEED', '1'))
    if not 0 < speed <= 16:
        raise ValueError('Expected KEV_SPEED in (0, 16]')
    latch = HOME / 'lockdown'
    if latch.exists():
        raise SystemExit('Locked after an unclean exit. Inspect the action log before rearming.')
    # Remains set even after SIGKILL, a container OOM, or a host crash.
    write(latch, b'Started. A clean stop will clear this file.', True)
    worker = None
    try:
        with (HOME/'current.kev').open('rb') as image:
            state = read_metadata(image)
            clock = os.environ.get('KEV_CLOCK', 'inherit')
            if clock == 'inherit':
                clock = state.get('clock','wall')
            if clock not in ('step','wall'):
                raise ValueError('Unknown KEV_CLOCK setting')
            state['clock'] = clock
            research = os.environ.get('KEV_RESEARCH', 'inherit')
            if research == 'inherit':
                research = state.get('research_mode', 'off')
            if research not in ('off','active','shadow'):
                raise ValueError('Unknown KEV_RESEARCH setting')
            state['research_mode'] = research
            senses = os.environ.get('KEV_SENSES', 'inherit')
            if senses == 'inherit':
                senses = state.get('senses', 'off')
            if senses not in ('active', 'shadow', 'off'):
                raise ValueError('Unknown KEV_SENSES setting')
            state['senses'] = senses
            mode = os.environ.get('KEV_MIXTURE', 'inherit')
            if mode == 'inherit':
                mode = state.get('mixture_mode', 'off')
            if mode not in ('off', 'active', 'shadow'):
                raise ValueError('Unknown KEV_MIXTURE setting')
            if mode != 'off':
                state['mixture_mode'] = mode
            seed_path = os.environ.get('KEV_OFFER_SEED')
            worker = Worker(image, state.get('variant','reference'),
                            discover='discovery' in state, mixture=mode,
                            offer_seed=Path(seed_path).read_bytes() if seed_path else None)
        if mode == 'off':
            state.pop('mixture_mode', None)
            state.pop('specialists', None)
        session = Residence(state, worker, speed)
        session.journal_segments = int(os.environ.get('KEV_JOURNAL_SEGMENTS', '0'))
        if not 0 <= session.journal_segments <= MAX_SEGMENTS:
            raise ValueError('Invalid KEV_JOURNAL_SEGMENTS limit')
        signal.signal(signal.SIGTERM, session.stop)
        signal.signal(signal.SIGINT, session.stop)
        journal(dict(at=time.time(), topic='Start', cycle=state['cycle'], speed=speed, senses=senses,
                     research=research, mixture=mode, clock=clock,
                     offer_seed=worker.offer_status if seed_path else 'unchanged',
                     revision=os.environ.get('KEV_BUILD','unknown')))
        session.run()
        worker.close()
        journal(dict(at=time.time(), topic='Stop', cycle=state['cycle']))
        latch.unlink()
    except BaseException as exc:
        if worker:
            worker.close()
        alert = dict(status='locked', updated=time.time(), error=type(exc).__name__)
        write(FEED/'live.json', encoded(alert))
        if isinstance(exc, WorkerFailure):
            alert.update(worker_error=exc.kind, frames=exc.frames)
        journal(alert)
        raise


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=['blank','seed','run','rearm','rollback','fork'])
    parser.add_argument('--parent')
    parser.add_argument('--digest')
    parser.add_argument('--variant',choices=['context','elapsed','adaptive','delayed','delayed-relational','recall','prospective','intent','masked','relational','withheld'])
    parser.add_argument('--garden-body', choices=['control','restricted'])
    parser.add_argument('--load-seed', type=int, default=0)
    parser.add_argument('--recall-mode', choices=['off','shadow','active'])
    parser.add_argument('--farm-world', action='store_true')
    parser.add_argument('--teacher', action='append', type=json.loads, default=[])
    parser.add_argument('--teaching', choices=['skill','lesson','both'], default='both')
    parser.add_argument('--skills', type=int, default=16)
    args = parser.parse_args()
    with (HOME/'owner').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.command == 'fork':
            fork(sys.stdin.buffer, args.parent, args.digest, args.variant, args.farm_world, args.teacher, args.teaching, args.skills,
                 args.garden_body, args.load_seed, args.recall_mode)
        elif args.command == 'blank':
            blank(args.variant, args.garden_body, args.load_seed, args.recall_mode)
        elif args.command == 'seed':
            if (HOME/'current.kev').exists():
                raise SystemExit('A resident already exists')
            checkpoint(initial_state(), Path('/seed/student.sqlite3').read_bytes())
        elif args.command == 'rearm':
            journal(dict(at=time.time(), topic='Manual rearm'))
            (HOME/'lockdown').unlink(missing_ok=True)
        elif args.command == 'rollback':
            # Keep the displaced checkpoint available for inspection.
            shutil.copyfile(HOME/'previous.kev', HOME/'restore.tmp')
            os.link(HOME/'current.kev', HOME/f'displaced-{time.time_ns()}.kev')
            (HOME/'restore.tmp').replace(HOME/'current.kev')
            journal(dict(at=time.time(), topic='Manual rollback'))
        else:
            supervise()


if __name__ == '__main__':
    main()
