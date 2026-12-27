"""Offline planner promotion. Never execute decisions or repeat feedback during import."""
import argparse
from contextlib import closing
import fcntl
from hashlib import file_digest, sha256
import io
import json
import sys
import time

from . import resident
from .episodic import EpisodicMemory
from .isolation import encoded, receive, send
from .prerequisites import Prerequisites


def index_memory(db, source, sink):
    """Worker only. Write derived tables without starting the learning loop."""
    memory = EpisodicMemory(db)
    Prerequisites(db)
    if db.execute('SELECT 1 FROM episode_observations LIMIT 1').fetchone():
        raise ValueError('Expected an unindexed resident')
    newest, = db.execute('SELECT max(id) FROM live_decisions').fetchone()
    send(sink, encoded(dict(newest=newest)))
    while True:
        msg = json.loads(receive(source, 8192))
        if msg['op'] == 'save':
            if db.execute('PRAGMA quick_check').fetchone() != ('ok',):
                raise ValueError('Database integrity check failed')
            send(sink, db.serialize())
            return
        if msg['op'] != 'index':
            raise ValueError('Index only')
        ident, obs = msg['id'], msg['observation']
        if not 0 < ident <= newest:
            raise ValueError('Observation outside checkpoint')
        memory.record(ident, obs, msg['stamp'])
        if msg.get('previous'):
            memory.link(*msg['previous'], ident)
        if 'ending' in msg:
            goal, action, success = msg['ending']
            scope = json.dumps([goal, 'actions'])
            row = (obs['stream'], scope, action, int(success))
            receipt = db.execute('SELECT stream,scope,action,success FROM live_decisions WHERE id=?',
                                 (ident,)).fetchone()
            if receipt and receipt != row:
                raise ValueError('Journal conflicts with settled feedback')
            with db:
                db.execute('INSERT INTO episode_endings VALUES (?,?,?,?,?)', (ident, *row))
        send(sink, b'true')


def reindex(state, worker, journal):
    """Forward only prior observations and the resident's already settled task receipts."""
    seen = last = count = endings = wins = 0
    previous = None
    for line in journal:
        e = json.loads(line)
        if e.get('topic') in ('Start', 'Stop', 'Fork'):
            previous = None
        if 'number' not in e:
            continue
        seen += 1
        if e['number'] != seen or e['id'] <= last:
            raise ValueError('Discontinuous decision history')
        last = e['id']
        if e['topic'] != 'Playground':
            continue
        o = e['observation']
        if o['stream'] != 'playground' or not o['symbols'] or e['action'] not in o['actions']:
            raise ValueError('Invalid observation')
        projection = {key:o.get(key) for key in ('stream','symbols','actions','reset_context','sensors')}
        record = dict(id=last, observation=projection, stamp=e['timing']['active'])
        if previous and not o.get('reset_context'):
            record['previous'] = previous
        # The supervisor recorded these same terminal ratings via Student.experience.
        # Never include ungraded effects, evaluator details or pending requests.
        if e.get('success') is not None:
            ok = e['success']
            if (type(ok) is not bool or not o.get('goal') or e.get('goal') != o['goal']
                    or e['reward'] != (1. if ok else -1.)):
                raise ValueError('Invalid task receipt')
            record['ending'] = (o['goal'], e['action'], ok)
            endings += 1
            wins += int(ok)
        if worker.call('index', **record) is not True:
            raise ValueError('Index failed')
        previous = (last, e['action'])
        count += 1
    scores = state['scores'].get('Delivery', {})
    if (last != worker.initial['newest'] or seen != state['events'] or count != state['playground']['steps']
            or endings != scores.get('trials', 0) or wins != scores.get('wins', 0)):
        raise ValueError('History does not cover the checkpoint')
    return dict(decisions=seen, observations=count, endings=endings, wins=wins, forecasts=0, agreements=0)


def target(state):
    variant = state.get('variant', 'reference')
    if variant not in ('reference', 'delayed') or 'promotion' in state:
        raise ValueError('Expected a resident without the planner')
    return 'delayed-relational' if variant == 'delayed' else 'relational'


def stage(source, sink, parent):
    state, image = resident.read_checkpoint(source)
    variant = target(state)
    with closing(resident.Worker(image, 'index')) as worker:
        del image
        summary = reindex(state, worker, source)
        image = worker.call('save')
    state.update(variant=variant, promotion=dict(summary, parent=parent))
    # Open the actual output with a fresh, confined learner before exporting it.
    with closing(resident.Worker(image, variant)) as check:
        check.call('graph')
    send(sink, encoded(state))
    send(sink, image)


def install(source, parent, expected):
    """Under the same ownership lock as run, atomically replace only the exact parent."""
    home = resident.HOME
    with (home/'owner').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if (home/'lockdown').exists():
            raise RuntimeError('Resident is locked')
        with (home/'current.kev').open('rb') as f:
            if file_digest(f, 'sha256').hexdigest() != parent:
                raise ValueError('Resident advanced or wrong volume')
        old, image = resident.restore()
        del image
        raw = source.read(resident.MAX_CHECKPOINT + 1)
        if len(raw) > resident.MAX_CHECKPOINT or sha256(raw).hexdigest() != expected:
            raise ValueError('Staged image changed')
        with io.BytesIO(raw) as f:
            state, image = resident.read_checkpoint(f)
            if f.read(1) or not image.startswith(b'SQLite format 3\0'):
                raise ValueError('Malformed checkpoint')
        del raw
        summary = state['promotion']
        if state != dict(old, variant=target(old), promotion=summary) or summary['parent'] != parent:
            raise ValueError('Original state changed')
        resident.checkpoint(state, image)
        resident.journal(dict(topic='Promotion', at=time.time(), variant=state['variant'], **summary))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('parent')
    p.add_argument('--install')
    args = p.parse_args()
    if args.install:
        install(sys.stdin.buffer, args.parent, args.install)
    else:
        stage(sys.stdin.buffer, sys.stdout.buffer, args.parent)
