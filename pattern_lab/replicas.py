"""Short, independent Student lifetimes on an empirical playground.

The solver never gets the real simulator. Both replicas start with the same
complete checkpoint and the same observed initial scene. Only the first
intervention differs. They run in lockstep on the worker's single event loop.
"""
import asyncio
from collections import defaultdict
from contextlib import AsyncExitStack, closing
import sqlite3

from .live_intentions import anchor
from .embodiment import embodied
from .research import append, DISCOUNT, DEPTH


def distance(source, target):
    labels = set(source.get('symbols') or ()) ^ set(target.get('symbols') or ())
    error = sum((x-y)**2 for x,y in zip(source.get('sensors') or (), target.get('sensors') or ()))
    return len(labels) + error


def design(research):
    cases = defaultdict(lambda: defaultdict(list))
    for before, action, effect, after in research.models['experimental'].frames:
        # Never pair a previous world's action with a different body schema.
        physical = getattr(research, 'scope', None)=='embodied'
        if embodied(before)!=physical or embodied(after)!=physical:
            continue
        cases[anchor(before)[:16]][action].append((before, effect, after))
    # Central asks about an untested creative recombination first. Require a
    # matching observed action at the starting position in the world model.
    backlog = research.central.setdefault('questions', [])
    while backlog:
        site, proposed, original = backlog.pop()
        choices = cases.get(site, {})
        if proposed in choices and original in choices and proposed != original:
            scene = choices[original][-1][0]
            if proposed in scene['actions']:
                return cases, scene, [original, proposed]
    for site in sorted(cases, key=lambda s: -len(cases[s])):
        choices = cases[site]
        for action, rows in choices.items():
            scene = rows[-1][0]
            other = [a for a in scene['actions'] if a in choices and a != action]
            if other:
                return cases, scene, [action, min(other, key=lambda a:len(choices[a]))]


async def lifetime(child, cases, scene, initial, stamp):
    path = []
    for step in range(DEPTH+2):
        site = anchor(scene)[:16]
        controls = cases.get(site, {})
        available = [a for a in scene['actions'] if a in controls]
        if not available:
            break
        # A singleton menu is an intervention inside the model only. Every
        # subsequent choice runs the full planner on supported alternatives.
        inputs = dict(scene, reset_context=not step, actions=available if step else [initial])
        decision = await child.decide(inputs, [v+2*(step+1) for v in stamp])
        action = decision['action']
        _, effect, following = min(reversed(controls[action]), key=lambda r:distance(scene, r[0]))
        if embodied(scene):
            # Only the private replica sees the archived successor. Its own
            # estimates, objectives and scores die with the in-memory copy.
            outcome = await child.experience(effect, after=following['sensors'])
        else:
            outcome = await child.experience(effect)
        path.append((site,action,outcome['reward']))
        scene = following
        await asyncio.sleep(0)
    return path


def discoveries(paths):
    """Keep only complete, equally long comparisons between the two branches."""
    def forecast(path):
        weights = [DISCOUNT**i for i in range(DEPTH)]
        return sum(w*row[2] for w,row in zip(weights,path))/sum(weights)
    left, right = paths
    if min(len(left),len(right)) < DEPTH or forecast(left) == forecast(right):
        return []
    winner = max(paths,key=forecast)
    return [[site, action, forecast(winner[i:])] for i,(site,action,_) in
            enumerate(winner[:len(winner)-DEPTH+1])]


async def rehearse(student):
    """Called only at a quiescent checkpoint. Never recurse inside replicas."""
    research = student.explorer.research
    if not research or student.open_task or not hasattr(student, 'stamp'):
        return
    state = research.central
    if research.count < state.get('next_run', 48):
        return
    # Keep three live pagers plus Python models comfortably below the
    # resident memory ceiling. Compact graph rollouts continue at any size.
    pages = student.db.execute('PRAGMA page_count').fetchone()[0]
    size = student.db.execute('PRAGMA page_size').fetchone()[0]
    if pages*size > 2*1024**3:
        state['capacity_skip'] = True
        return
    state.pop('capacity_skip', None)
    experiment = design(research)
    if not experiment:
        return
    cases, scene, actions = experiment
    state['next_run'] = research.count + 192
    if student.db.in_transaction:
        raise RuntimeError('Cannot fork a writing database')
    async with AsyncExitStack() as stack:
        replicas = []
        for _ in actions:
            db = stack.enter_context(closing(sqlite3.connect(':memory:')))
            db.execute('PRAGMA temp_store=MEMORY')
            db.execute('PRAGMA trusted_schema=OFF')
            student.db.backup(db)
            db.execute('PRAGMA max_page_count='+str(pages+16384))
            child = type(student)(db, **student.configuration)
            child.explorer.senses = student.explorer.senses
            child.explorer.delayed.mode = student.explorer.delayed.mode
            if embodied(scene):
                child.body_mode = student.body_mode
            child.set_research(research.mode)
            await child.engine.start()
            stack.push_async_callback(child.engine.stop)
            replicas.append(child)
        paths = await asyncio.gather(*(lifetime(child,cases,scene,action,student.stamp)
                                      for child,action in zip(replicas,actions)), return_exceptions=True)
        for path in paths:
            if isinstance(path, BaseException):
                raise path
    state['replicas'] = state.get('replicas', 0) + len(paths)
    state['imagined'] = state.get('imagined', 0) + sum(map(len, paths))
    # Publish a single bounded record at the next real decision. Keep
    # both paths, including incomplete comparisons and ties, for audit.
    state['rehearsal'] = paths
    candidates = discoveries(paths)
    for candidate in candidates:
        append(research.models['experimental'].replica, candidate, 128)
    state['discoveries'] = state.get('discoveries', 0) + len(candidates)
