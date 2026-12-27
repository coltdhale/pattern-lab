"""A live learner in memory. The supervisor alone sees the world and its labels."""
import asyncio
from collections import Counter
from itertools import combinations
import json
import math
import sqlite3
import sys

from .associations import Associations
from .isolation import confine, encoded, receive, send, MAX_MEMORY, MAX_REPORT
from .live import LiveEngine
from .network_view import graph, stats


def retire_receipts(db, keep=8192):
    """The resident has no late external ratings. Bound recall for continuous streams.

    Preserve the learned graph, utilities, skill counts and latest tick. The
    supervisor holds the full audit history independently of this recall window.
    """
    if db.execute('SELECT 1 FROM live_credit_pending LIMIT 1').fetchone():
        return
    # After 4,096 decisions a single cue vote carries < 2e-9 weight.
    latest = db.execute('SELECT tick FROM live_decisions ORDER BY id DESC LIMIT 1').fetchone()
    if latest:
        db.execute('DELETE FROM live_cue_models WHERE tick<? AND samples<=2',
                   (latest[0]-4096,))
    # Index the last 2,048 playground observations for similarity searches.
    # The exact transition graph remains available when scenes recur.
    first_scene = db.execute("""SELECT id,scope FROM live_decisions WHERE stream='playground'
                                ORDER BY id DESC LIMIT 1 OFFSET 2047""").fetchone()
    if first_scene:
        seen, scope = first_scene
        db.execute('DELETE FROM live_state_keys WHERE scope=? AND seen<?', (scope,seen))
    first = db.execute('SELECT id FROM live_decisions ORDER BY id DESC LIMIT 1 OFFSET ?',
                       (keep-1,)).fetchone()
    if first:
        # An open exploration stream can span thousands of interleaved
        # exercises. Only keep parent references within the recall window.
        boundary = db.execute("""SELECT id FROM live_decisions
            WHERE id<=? AND parent IS NULL ORDER BY id DESC LIMIT 1""", first).fetchone()
        if boundary is None or first[0]-boundary[0] > 1024:
            boundary = first
        db.execute('UPDATE live_decisions SET parent=NULL WHERE id>=? AND parent<?',
                   (boundary[0], boundary[0]))
        for table, key in [('live_skill_votes','endpoint'), ('live_skill_votes','start'),
                           ('live_returns','endpoint'), ('live_returns','decision'),
                           ('live_reflection','decision_id'), ('live_alternatives','origin'),
                           ('live_provisional_failures','decision'), ('live_decisions','id')]:
            db.execute(f'DELETE FROM {table} WHERE {key}<?', boundary)
    db.execute('''DELETE FROM pathway_experiences WHERE rowid IN (
        SELECT rowid FROM pathway_experiences ORDER BY surprise DESC, rowid DESC LIMIT -1 OFFSET 2048)''')


class Exploration:
    """Share exposure across changing memories, lighting and action menus."""

    def __init__(self, db):
        self.db = db
        db.execute("""CREATE TABLE IF NOT EXISTS play_exposure (
            context TEXT, action TEXT, visits INTEGER, PRIMARY KEY(context,action))""")
        db.execute("""CREATE TABLE IF NOT EXISTS play_predictions (
            context TEXT, action TEXT, expected TEXT, fast REAL, slow REAL,
            trials INTEGER, hits INTEGER, PRIMARY KEY(context,action))""")
        db.execute('CREATE TABLE IF NOT EXISTS play_frames (id INTEGER PRIMARY KEY, nodes TEXT, action TEXT)')
        self.pending = None

    @staticmethod
    def context(item):
        return json.dumps(item.get('sensors') or item.get('symbols') or item.get('image'))

    @staticmethod
    def progress(fast, slow, trials):
        # Require a falling error rate. Discount short runs and erratic effects.
        return max(0., slow-fast) * (1-fast) * trials/(trials+2)

    def bonuses(self, item, options):
        def counts(key):
            return dict(self.db.execute('SELECT action,visits FROM play_exposure WHERE context=?', (key,)))
        local = counts(self.context(item))
        general = counts('')
        recent = dict(self.db.execute('SELECT action,count(*) FROM play_frames GROUP BY action'))
        gains = {a: self.progress(fast, slow, n) for a,fast,slow,n in self.db.execute(
            'SELECT action,fast,slow,trials FROM play_predictions WHERE context=?',
            (self.context(item),))}
        # Encourage trying a rarely available control, even if most observations
        # have never repeated exactly. The planner can still choose a familiar one.
        trials = math.log(2 + sum(local.values()))
        # A control first introduced late in life can otherwise monopolize
        # exploration until it catches up with years of accumulated exposure.
        return {a: (math.sqrt(trials / (1 + local.get(a, 0))) +
                    1 / math.sqrt(1 + general.get(a, 0))) / math.sqrt(1 + recent.get(a, 0))
                   + gains.get(a, 0.) for a in options}

    def record(self, item, action):
        key = (self.context(item), action)
        prior = self.db.execute("""SELECT expected,fast,slow,trials,hits FROM play_predictions
                                   WHERE context=? AND action=?""", key).fetchone()
        self.pending = key, prior
        self.db.executemany("""INSERT INTO play_exposure VALUES (?,?,1)
            ON CONFLICT(context,action) DO UPDATE SET visits=visits+1""",
                            ((key, action) for key in ('', self.context(item))))

    def observe(self, effect, nodes):
        key, prior = self.pending
        self.pending = None
        expected, fast, slow, trials, hits = prior or ('null', .5, .5, 0, 0)
        correct = None
        if prior:
            correct = json.loads(expected) == effect
            error = float(not correct)
            fast += .5 * (error - fast)
            slow += .1 * (error - slow)
            trials += 1
            hits += int(correct)
        with self.db:
            self.db.execute('INSERT OR REPLACE INTO play_predictions VALUES (?,?,?,?,?,?,?)',
                            (*key, json.dumps(effect), fast, slow, trials, hits))
            self.db.execute('INSERT INTO play_frames(nodes,action) VALUES (?,?)', (json.dumps(nodes),key[1]))
            self.db.execute('DELETE FROM play_frames WHERE id <= (SELECT max(id)-64 FROM play_frames)')
        return dict(expected=json.loads(expected), correct=correct, trials=trials, hits=hits,
                    progress=round(self.progress(fast, slow, trials), 5))

    def replay(self, memory):
        """Reserve one proposal for a recurring pair above chance co-occurrence."""
        singles, pairs = Counter(), Counter()
        frames = self.db.execute('SELECT nodes FROM play_frames ORDER BY id').fetchall()
        for row, in frames:
            nodes = sorted(set(json.loads(row)))
            singles.update(nodes)
            pairs.update(combinations(nodes, 2))
        # Rank by excess joint observations. Avoid promoting ubiquitous signals.
        scores = Counter()
        for (left, right), n in pairs.items():
            excess = n * len(frames) - singles[left] * singles[right]
            if n >= 2 and excess > 0:
                scores[left, right] = excess
        with self.db:
            for pair, _ in scores.most_common(32):
                if memory.propose(pair):
                    return 1
        return 0


class Student:
    def __init__(self, db):
        self.events = []

        async def publish(event):
            self.events.append(event)

        self.engine = LiveEngine(db, Associations(db), publish, cooldown=0, allow_external=False,
                                 background_credit=False, clock=lambda: self.stamp)
        self.engine.defer_sensory_checkpoint = True
        self.db = db
        self.graph_bytes = 0
        self.database_bytes = stats(self.engine)['bytes']
        self.engine.sensory.elastic = True
        self.explorer = Exploration(db)
        self.engine.decisions.exploration['playground'] = self.explorer
        db.execute('CREATE TABLE IF NOT EXISTS play_effects (effect TEXT PRIMARY KEY, encounters INTEGER NOT NULL)')
        db.execute('CREATE TABLE IF NOT EXISTS resident_state (id INTEGER PRIMARY KEY, rng TEXT, cursor INTEGER)')
        saved = db.execute('SELECT rng,cursor FROM resident_state WHERE id=1').fetchone()
        if saved:
            version, internal, gaussian = json.loads(saved[0])
            self.engine.decisions.rng.setstate((version, tuple(internal), gaussian))
            self.engine.pathways.cursor = saved[1]
        self.last = None
        self.open_task = None
        self.start = db.execute('SELECT coalesce(max(id),0) FROM live_decisions').fetchone()[0]

    async def decide(self, inputs, stamp):
        self.stamp = stamp
        self.engine.sensory.can_expand = (self.graph_bytes < MAX_REPORT * .75 and
                                          self.database_bytes < MAX_MEMORY * .75)
        self.events.clear()
        item = await self.engine.submit(**inputs)
        await self.engine.queue.join()
        if any(e['type'] == 'processing_error' for e in self.events):
            raise RuntimeError('Observation failed')
        d = next(e for e in self.events if e['type'] == 'live_decision')
        self.last = (item['stream'], d['decision_id'])
        treatment = self.engine.pathways.recent[item['stream']]
        active = list(dict.fromkeys([s.removeprefix('sense/') for s in treatment['nodes']] +
                     [s for e in self.events if e['type'] == 'sensory_learning' for s in e['active']]))
        reply = next((e for e in self.events if e['type'] == 'output'), {})
        evidence = d.get('proposal') or (reply.get('evidence') or [{}])[0]
        votes = {k: round(v['score'], 4) for k, v in d['alternatives'].items()}
        return dict(id=d['decision_id'], action=d['action'], reason=d['decision'], votes=votes,
                    score=reply.get('score'), strategy=d['strategy'], timing=d['timing'],
                    rule=evidence.get('rule') if isinstance(evidence, dict) else None,
                    active=active[:100], resources=d['resources'], memory=len(d['memory']['ages']),
                    skill=d['skill'], count=stats(self.engine))

    async def rate(self, reward, done, success):
        await self.engine.feedback(*self.last, reward, terminal=done, success=success)
        while self.engine.decisions.episodes.pending():
            self.engine.decisions.episodes.resume()
        self.last = None

    async def experience(self, effect, task=False, success=None):
        """Separate free exploration from externally verified outcomes."""
        if not self.last or self.last[0] != 'playground':
            raise ValueError('Missing exploration decision')
        # Replay the observations available before choosing. The action and
        # its eventual outcome must never be arguments of a proposed pair.
        frame = self.engine.pathways.recent['playground']
        nodes = [f.name for f in frame['selected']][:24]
        nodes.extend([n for n in frame['nodes'] if n.startswith('pair/')][:8])
        forecast = self.explorer.observe(effect, nodes)
        encounters = 0
        if effect is not None:
            with self.db:
                encounters = self.db.execute("""INSERT INTO play_effects VALUES (?,1)
                    ON CONFLICT(effect) DO UPDATE SET encounters=encounters+1 RETURNING encounters""",
                    (json.dumps(effect),)).fetchone()[0]
        if task:
            self.open_task = self.open_task or self.last[1]
            reward = -.01 if success is None else (1. if success else -1.)
            await self.rate(reward, success is not None, success)
            if success is not None:
                self.open_task = None
        else:
            reward = round((1 / math.sqrt(encounters) if encounters else 0) - .1, 5)
            await self.engine.feedback(*self.last, reward, intrinsic=True)
        self.last = None
        return dict(reward=reward, encounters=encounters, forecast=forecast)

    def review(self):
        pathways = self.engine.pathways
        alternative = self.engine.decisions.world.dream()
        recurring = self.explorer.replay(pathways.memory)
        return dict(pairs=recurring + pathways.dream(limit=2-recurring),
                    recurring=recurring, alternative=bool(alternative))

    def snapshot(self):
        with self.db:
            self.engine.sensory.checkpoint()
            self.engine.text_stream.save(self.db)
            self.db.execute('INSERT OR REPLACE INTO resident_state VALUES (1,?,?)',
                            (json.dumps(self.engine.decisions.rng.getstate()), self.engine.pathways.cursor))
            # Only completed trajectories are compacted. The supervisor keeps
            # the independent action journal outside this database.
            end = self.open_task-1 if self.open_task else self.db.execute(
                'SELECT coalesce(max(id),0) FROM live_decisions').fetchone()[0]
            self.db.execute('''UPDATE live_decisions SET evidence=json_object(
                'world',json_extract(evidence,'$.world'),'resources',json_extract(evidence,'$.resources'))
                WHERE id>? AND id<=?''', (self.start, end))
            self.start = end
            self.db.execute('DELETE FROM live_events WHERE id < (SELECT max(id)-256 FROM live_events)')
            retire_receipts(self.db)
        image = self.db.serialize()
        self.database_bytes = len(image)
        return image


async def run():
    source, sink = sys.stdin.buffer, sys.stdout.buffer
    db = sqlite3.connect(':memory:')
    db.execute('SELECT randomblob(8)').fetchone()
    confine()
    send(sink, b'ready')
    db.deserialize(receive(source, MAX_MEMORY))
    db.executescript('PRAGMA temp_store=MEMORY; PRAGMA trusted_schema=OFF; PRAGMA max_page_count=32768;')
    student = Student(db)
    engine = student.engine
    await engine.start()
    send(sink, encoded(stats(engine)))
    while True:
        msg = json.loads(receive(source, 8192))
        match msg['op']:
            case 'observe':
                result = await student.decide(msg['input'], msg['stamp'])
            case 'experience':
                result = await student.experience(msg['effect'], msg.get('task',False), msg.get('success'))
            case 'rate':
                await student.rate(*msg['result'])
                result = True
            case 'review':
                result = student.review()
            case 'graph':
                payload = encoded(graph(engine))
                student.graph_bytes = len(payload)
                send(sink, payload)
                continue
            case 'save':
                send(sink, student.snapshot())
                continue
            case 'exit':
                return
            case _:
                raise ValueError('Unknown command')
        send(sink, encoded(result))


if __name__ == '__main__':
    asyncio.run(run())
