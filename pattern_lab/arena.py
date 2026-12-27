"""Repeatable room challenges using an isolated, persistent live learner."""
import asyncio
from datetime import datetime, timezone
import json
from pathlib import Path
import random
import sqlite3
import threading
import shutil
from typing import Literal
from fastapi import Query

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from .associations import Associations
from .live import LiveEngine
from .store import DB_PATH
from .arena_schedule import block
from .arena_checkpoint import EpisodeDB, include, recover
from .live_resources import Resources

router = APIRouter()
directory = Path(DB_PATH).parent / 'arena'
lock = threading.Lock()
training_path = directory / 'context.sqlite3'
Profile = Literal['classic', 'varied', 'transfer']
cases = {
    'Choice': ('choice', False, False),
    'Hidden cue': ('choice', True, False),
    'Navigation': ('movement', False, False),
    'Reversal': ('movement', False, True),
    'Recovery': ('movement', False, False),
}


def arena_db(job):
    # Never modify the original 60k learner. Unfamiliar layouts learn in a
    # separate branch of the new learner and cannot leak into later practice.
    if job.get('profile') != 'transfer':
        if job['completed'] and not training_path.exists():
            raise RuntimeError('Missing practice memory for interrupted run')
        return sqlite3.connect(training_path)
    path = directory / (job['id'] + '-transfer.sqlite3')
    if not path.exists():
        if job['completed']:
            raise RuntimeError('Missing transfer memory for interrupted run')
        if training_path.exists():
            if shutil.disk_usage(directory).free < training_path.stat().st_size + 1024**3:
                raise RuntimeError('Insufficient space for an isolated learner copy')
            staging = path.with_suffix('.copy')
            staging.unlink(missing_ok=True)
            source = sqlite3.connect(training_path)
            dest = sqlite3.connect(staging)
            try:
                source.backup(dest)
            finally:
                dest.close()
                source.close()
            staging.replace(path)
    return sqlite3.connect(path)


def rest(engine, replay):
    """Use gaps between episodes for bounded, explicitly hypothetical work."""
    if engine.processing or not engine.queue.empty():
        return None
    proposal = engine.decisions.world.dream()
    pairs = engine.pathways.dream(limit=2) if replay else 0
    if replay:
        # Bound pending arena replay independently of durable learned models.
        with engine.db:
            engine.db.execute("""DELETE FROM pathway_experiences WHERE rowid IN (
                SELECT rowid FROM pathway_experiences ORDER BY surprise DESC,rowid DESC
                LIMIT -1 OFFSET ?)""", (engine.pathways.budget * engine.decisions.world.budget,))
    return dict(alternative=proposal, new_pairs=pairs)


async def play_episode(engine, events, trial, name, job, number):
    world = trial.world
    frames = world.reset(condition=trial.condition)
    trace = []
    episode = dict(width=world.width, image=frames[-1].image, target=trial.condition.target_side,
                   actions=trial.actions)
    while True:
        scene = frames[-1]
        cue = frames[0].text
        events.clear()
        # Only observable inputs enter the learner. Labels, layout profile,
        # control mapping and the correct action stay with the evaluator.
        observation = await engine.submit(
            image=scene.image, sensors=list(scene.sensors), text=cue, stream='arena',
            goal=world.mode, actions=list(trial.actions), reset_context=not trace)
        await engine.queue.join()
        decision = next((e for e in events if e['type'] == 'live_decision'), None)
        if not decision:
            raise RuntimeError(f"Decision failed at {observation['id']}")
        action = decision['action']
        before = world.position
        outcome = world.step(action)
        feedback = await engine.feedback('arena', decision['decision_id'], outcome.reward,
                                         terminal=outcome.done,
                                         success=outcome.success if outcome.done else None)
        memory = decision['memory']
        plan = decision['alternatives'][action]
        if not trace:
            episode['opening_visits'] = plan['state_visits']
        step = dict(before=before, after=world.position, cue=cue, action=action,
                    reward=outcome.reward, decision=decision['decision_id'], skill=decision['skill'],
                    expected=decision['expected_return'], retained=len(memory['ages']),
                    completion=decision['expected_completion'], route_completion=plan['route_completion'],
                    resources=decision['resources'],
                    priorities={name: round(data['priority'], 6)
                                for name, data in decision['resource_evidence'].items()},
                    expired=memory['expired'], extended=len(memory['extended']),
                    transfer=bool(plan['transfer']), dream_applied=plan['dream'],
                    abstract_prior=plan['abstract_prior'],
                    sustained=len(memory['focus']), effect=bool(memory['effect']),
                    held=[k.split('/')[1] for k in memory['keys'] if k.startswith('held/')],
                    exploration=plan['adaptive_exploration'],
                    exploration_scale=plan['exploration_scale'],
                    repeats=plan['repeats'], repeat_cost=plan['repeat_cost'])
        if decision['behavior'] and decision['behavior']['pressure']:
            step['dominance'] = decision['behavior']
        trace.append(step)
        if job:
            job['frame'] = dict(**episode, name=name, mode=world.mode,
                                reversed=world.reverse_controls, number=number,
                                steps=trace.copy(), success=outcome.success, done=outcome.done)
        if outcome.done:
            # Arena episodes are finite. Finish all chunks inside the same
            # checkpoint before compacting the original feature forecasts.
            summary = dict(feedback['episode'], chunks=1)
            while summary['pending']:
                page = engine.decisions.episodes.resume(summary['endpoint'])
                if page is None:
                    raise RuntimeError('Missing credit continuation for arena episode')
                for prefix in ('cue', 'extended'):
                    count, gain = prefix + '_forecasts', prefix + '_gain'
                    total = summary[count] + page[count]
                    if total:
                        summary[gain] = (summary[count] * (summary[gain] or 0.) +
                                         page[count] * (page[gain] or 0.)) / total
                    summary[count] = total
                summary['chunks'] += 1
                summary['credited'] += page['credited']
                summary['newly_credited'] += page['newly_credited']
                summary.update(pending=page['pending'], earliest_return=page['earliest_return'],
                               learned_skill=page['learned_skill'])
            # Arena ratings have fully resolved. Keep the snapshots needed
            # by LiveWorld.rate without duplicating large feature vectors.
            # Standalone live receipts remain untouched.
            with engine.db:
                engine.db.execute("""UPDATE live_decisions
                    SET evidence=json_object('world',json_extract(evidence,'$.world'),
                                             'resources',json_extract(evidence,'$.resources'))
                    WHERE id BETWEEN ? AND ? AND stream='arena'""",
                                  (trace[0]['decision'], trace[-1]['decision']))
            return dict(**episode, success=outcome.success, steps=trace,
                        credit=summary, actions_used=len(trace))
        frames = outcome.frames


async def simulate(db, names, job=None):
    events = []

    async def publish(event):
        events.append(event)

    db = EpisodeDB(db)
    engine = LiveEngine(db, Associations(db), publish, background_credit=False)
    engine.defer_sensory_checkpoint = True
    if job:
        engine.pathways.resources.pool = Resources.validate(job.get('work_shares', 80))
        db.prepare(engine, job)
    await engine.start()
    results = []
    names = list(names)
    start = job['completed'] if job else 0
    total = job['total'] if job else 12 * len(names)
    profile = job.get('profile', 'classic') if job else 'classic'
    seed = job['seed'] if job else 42
    try:
        for index in range(start // 12, (total + 11) // 12):
            name = names[index % len(names)]
            mode, delayed, reverse = cases[name]
            trials = block(mode, delayed, reverse, profile, seed, index, index // len(names))
            episodes = []
            for slot, trial in enumerate(trials):
                number = index * 12 + slot + 1
                if number <= start or number > total:
                    continue
                if job:
                    while paused.is_set() and not stop.is_set():
                        await asyncio.sleep(.2)
                    if stop.is_set():
                        return
                    if shutil.disk_usage(directory).free < 1024**3:
                        raise RuntimeError('Stopped to reserve 1 GiB of disk space')
                boundary = number % 12 == 0 or number == total
                with db.episode():
                    episode = await play_episode(engine, events, trial, name, job, number)
                    episode['dream'] = rest(engine, boundary)
                    if job:
                        line = json.dumps(dict(number=number, challenge=name, **episode), separators=(',', ':'))
                        db.snapshot(engine, job['id'], number, line)
                    else:
                        engine.sensory.checkpoint()
                if job:
                    with (directory / (job['id'] + '.jsonl')).open('a', encoding='utf-8') as output:
                        print(line, file=output)
                    include(job, name, episode)
                    if boundary:
                        save(job)
                else:
                    episodes.append(episode)
            if not job:
                wins = sum(e['success'] for e in episodes)
                results.append(dict(name=name, mode=mode, reversed=reverse, wins=wins,
                                    passed=wins >= 10, episodes=episodes))
        if not job:
            return dict(challenges=results, memory=engine.decisions.status(),
                        passed=all(c['passed'] for c in results))
    finally:
        await engine.stop()
        if job:
            job['memory'] = engine.decisions.status()


@router.get('/arena')
def page():
    return FileResponse(Path(__file__).with_name('arena.html'))


@router.get('/api/arena')
def history():
    return dict(running=lock.locked(), names=list(cases),
                reports=sorted((p.stem for p in directory.glob('*.json')), reverse=True))


@router.get('/api/arena/{run_id}')
def report(run_id: str):
    if not run_id.isdigit() or len(run_id) != 20:
        raise HTTPException(404)
    path = directory / (run_id + '.json')
    if not path.is_file():
        raise HTTPException(404)
    return FileResponse(path, filename=path.name)


@router.post('/api/arena')
def run(challenge: str = 'Suite'):
    if challenge != 'Suite' and challenge not in cases:
        raise HTTPException(422, 'Unknown challenge')
    if not lock.acquire(blocking=False):
        raise HTTPException(409, 'A challenge is already running')
    try:
        directory.mkdir(exist_ok=True, parents=True)
        now = datetime.now(timezone.utc)
        ident = now.strftime('%Y%m%d%H%M%S%f')
        warm_start = training_path.exists()
        db = sqlite3.connect(training_path)
        try:
            result = asyncio.run(simulate(db, cases if challenge == 'Suite' else [challenge]))
        finally:
            db.close()
        result.update(id=ident, started=now.isoformat(), challenge=challenge, seed=42,
                      required=10, learning=True, profile='classic', learner='adaptive',
                      work_shares=Resources.configured_pool(), warm_start=warm_start)
        temp = directory / (ident + '.tmp')
        temp.write_text(json.dumps(result, indent=2), encoding='utf-8')
        temp.replace(temp.with_suffix('.json'))
        return result
    finally:
        lock.release()


stop = threading.Event()
paused = threading.Event()
current = {}


def save(job):
    tmp = directory / (job['id'] + '.tmp')
    tmp.write_text(json.dumps(job))
    tmp.replace(tmp.with_suffix('.json'))


def worker(job):
    try:
        db = arena_db(job)
        try:
            db.execute('PRAGMA journal_mode=WAL')
            db.execute('PRAGMA synchronous=FULL')
            asyncio.run(simulate(db, [c['name'] for c in job['challenges']], job))
        finally:
            db.close()
        job['status'] = 'complete' if job['completed'] == job['total'] else 'stopped'
        job['passed'] = job['status'] == 'complete' and all(c['passed'] for c in job['challenges'])
    except Exception as exc:
        job.update(status='error', error=str(exc))
    finally:
        try:
            save(job)
        finally:
            lock.release()


@router.post('/api/arena/live/start', status_code=202)
def start_live(challenge: str = 'Suite', episodes: int = Query(60, ge=1, le=60000),
               profile: Profile = 'classic', seed: int | None = Query(None, ge=0, le=2147483647)):
    global current
    if challenge != 'Suite' and challenge not in cases:
        raise HTTPException(422, 'Unknown challenge')
    if not lock.acquire(False):
        raise HTTPException(409, 'Already running')
    try:
        directory.mkdir(exist_ok=True, parents=True)
        now = datetime.now(timezone.utc)
        stop.clear()
        paused.clear()
        if profile == 'classic':
            seed = 42
        elif seed is None:
            seed = random.SystemRandom().randrange(2**31)
        current = dict(id=now.strftime('%Y%m%d%H%M%S%f'), started=now.isoformat(),
                       total=episodes, completed=0, status='running', challenge=challenge,
                       learning=True, seed=seed, profile=profile, learner='adaptive',
                       work_shares=Resources.configured_pool(),
                       warm_start=training_path.exists(), passed=False, challenges=[
                           dict(name=k, mode=v[0], reversed=v[2], wins=0, attempts=0,
                                passed=False, episodes=[]) for k,v in cases.items()
                           if challenge in ('Suite', k)])
        save(current)
        threading.Thread(target=worker, args=(current,), daemon=True).start()
        return {'id': current['id']}
    except Exception:
        lock.release()
        raise


@router.get('/api/arena/live/status')
def progress():
    return {**{k:v for k,v in current.copy().items() if k != 'challenges'},
            'paused': paused.is_set(), 'scores': [
                {k:v for k,v in group.items() if k != 'episodes'}
                for group in current.get('challenges', [])]}


@router.post('/api/arena/live/control')
def control(command: str):
    if command not in ('pause','resume','stop') or current.get('status') != 'running':
        raise HTTPException(409)
    {'pause': paused.set, 'resume': paused.clear, 'stop': stop.set}[command]()
    return progress()


@router.get('/api/arena/{run_id}/trace')
def trace_file(run_id: str):
    path = directory / (run_id + '.jsonl')
    if not run_id.isdigit() or len(run_id) != 20 or not path.is_file():
        raise HTTPException(404)
    return FileResponse(path, filename=path.name)


@router.get('/api/arena/{run_id}/outcomes')
def outcomes(run_id: str, offset: int = Query(0, ge=0), details: bool = False):
    """Read only complete records. A live reader can resume at the next byte."""
    if not run_id.isdigit() or len(run_id) != 20:
        raise HTTPException(404)
    path = directory / (run_id + '.jsonl')
    if not path.is_file():
        raise HTTPException(404)
    results, breakdown = {}, {}
    with path.open('rb') as stream:
        if offset:
            stream.seek(offset - 1)
            if stream.read(1) != b'\n':
                raise HTTPException(422, 'Expected an episode boundary')
        for line in stream:
            if not line.endswith(b'\n'):
                break
            row = json.loads(line)
            results.setdefault(row['challenge'], []).append(int(row['success']))
            if details:
                steps = row['steps']
                second = None
                if (row['challenge'] in cases and cases[row['challenge']][0] == 'movement'
                        and len(steps) > 1 and 0 < steps[1]['before'] < row.get('width', 5)-1):
                    second = steps[1]['action']
                breakdown.setdefault(row['challenge'], []).append([
                    row['target'], second, len(steps), row.get('width', 5),
                    any(s.get('extended') for s in steps), row.get('opening_visits')])
            offset += len(line)
    return dict(offset=offset, results=results, **({'breakdown': breakdown} if details else {}))


@router.post('/api/arena/{run_id}/resume', status_code=202)
def resume_run(run_id: str):
    global current
    if not lock.acquire(False):
        raise HTTPException(409, 'Already running')
    try:
        reports = sorted(directory.glob('*.json'))
        if not reports or reports[-1].stem != run_id:
            raise HTTPException(409, 'Only the latest run can be resumed')
        job = json.loads(reports[-1].read_text())
        if job.get('learner') != 'adaptive':
            raise HTTPException(409, 'Historical runs use a different learner')
        if job.get('status') not in ('running', 'error', 'stopped'):
            raise HTTPException(409, 'Expected an interrupted or stopped run')
        try:
            db = arena_db(job)
            try:
                recover(db, job, directory / (run_id + '.jsonl'))
            finally:
                db.close()
        except (RuntimeError, sqlite3.Error, OSError) as exc:
            raise HTTPException(409, str(exc)) from exc
        job['status'] = 'running'
        job.pop('error', None)
        job.setdefault('restarts_after', []).append(job['completed'])
        current = job
        stop.clear()
        paused.clear()
        save(job)
        threading.Thread(target=worker, args=(job,), daemon=True).start()
        return {'completed': job['completed']}
    except Exception:
        lock.release()
        raise
