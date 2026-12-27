"""Persistent world mechanics and learning, with no access to live state."""
import json
import sqlite3
import unittest

from pattern_lab.network_view import graph
from pattern_lab.playground import Playground, create, room, WIDTH, HEIGHT, DIRECTIONS
from pattern_lab.resident_worker import Student, retire_receipts
from pattern_lab.sensory_lab import SensoryLab


class Environment(unittest.TestCase):
    def test_walls_doors_and_saved_changes(self):
        world = Playground(create())
        for step in ('east', 'east', 'take'):
            world.act(step)
        self.assertEqual(world.s['hand'], 'rope')
        self.assertNotIn('east', world.observation()['actions'])
        with self.assertRaises(ValueError):
            world.act('east')
        world.act('open east')
        world.act('east')
        world.act('drop')
        resumed = Playground(json.loads(json.dumps(world.s)))
        self.assertEqual(resumed.s['tile'], 12)
        self.assertEqual(resumed.s['rooms_seen'], ['Garden', 'Library'])
        self.assertEqual(resumed.at_hand(), 'rope')
        self.assertIn('west', resumed.menu())
        resumed.act('close west')
        self.assertNotIn('west', resumed.menu())
        with self.assertRaises(ValueError):
            resumed.act('unknown')

    def test_every_floor_reachable_and_no_crossing_a_wall(self):
        world = Playground(create())
        for door in world.s['doors']:
            door['open'] = True
        frontier, seen = [0], set()
        while frontier:
            tile = frontier.pop()
            if tile in seen:
                continue
            seen.add(tile)
            world.s['tile'] = tile
            for direction in DIRECTIONS:
                target, door = world.neighbor(direction)
                if target is not None:
                    self.assertEqual(abs(target%WIDTH - tile%WIDTH)+abs(target//WIDTH - tile//WIDTH), 1)
                    self.assertEqual(room(target) != room(tile), bool(door))
                    frontier.append(target)
        self.assertEqual(seen, set(range(WIDTH*HEIGHT)))

    def test_local_sensing_clock_trade_and_inventory(self):
        world = Playground(create())
        start = world.observation()
        self.assertNotIn('Kit', str(start))
        self.assertNotIn('doors', start)
        self.assertNotIn('goal', start)
        self.assertNotIn('trade', world.menu())
        for action in ('east','east','take','west','west','trade','talk'):
            world.act(action)
        self.assertEqual(world.s['inhabitants']['Ada']['item'], 'rope')
        self.assertEqual(world.s['hand'], 'harp')
        world.advance(9)
        self.assertNotEqual(world.s['inhabitants']['Ada']['tile'], 1)
        world.advance(91)
        self.assertFalse(world.s['light'])
        self.assertNotEqual(world.observation()['image'], start['image'])
        world.advance(180)
        self.assertEqual(world.s['day'], 2)
        self.assertTrue(world.s['light'])
        self.assertEqual(world.s['inhabitants']['Ada']['item'], 'rope')

    def test_stations_are_optional(self):
        world = Playground(create())
        for action,tile in world.s['stations'].items():
            world.s['tile'] = tile
            self.assertIn(action, world.menu())
            self.assertIn('wait', world.menu())
            self.assertIn('review', world.menu())
            world.act('wait')
            self.assertEqual(world.s['tile'], tile)


class ExplorationStudy(unittest.IsolatedAsyncioTestCase):
    async def learner(self, image=None):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        if image:
            db.deserialize(image)
        student = Student(db)
        await student.engine.start()
        self.addAsyncCleanup(student.engine.stop)
        return student

    async def test_curiosity_and_exposure_persist_without_fake_wins(self):
        item = dict(stream='playground', sensors=[.5,.2], actions=['alpha'])
        student = await self.learner()
        await student.decide(item, [1,100])
        result = await student.experience(['signal', 4])
        self.assertEqual(result['encounters'], 1)
        resumed = await self.learner(student.snapshot())
        explorer = resumed.engine.decisions.exploration['playground']
        bonus = explorer.bonuses(item, ['alpha', 'beta'])
        self.assertGreater(bonus['beta'], bonus['alpha'])
        await resumed.decide(item, [2,101])
        again = await resumed.experience(['signal', 4])
        self.assertEqual(again['encounters'], 2)
        self.assertLess(again['reward'], result['reward'])
        self.assertNotIn('Skill', graph(resumed.engine)['counts'])
        with self.assertRaises(ValueError):
            await resumed.experience(['signal', 4])

    async def test_interleaved_streams_compact_without_dangling_parents(self):
        student = await self.learner()
        for i in range(12):
            if i % 3 == 1:
                await student.decide(dict(text='A word.', stream='session',reset_context=True), [i,100+i])
            else:
                await student.decide(dict(stream='playground', sensors=[.5],actions=['go']),[i,100+i])
                await student.experience(['position',i])
        retire_receipts(student.db, keep=4)
        self.assertFalse(student.db.execute('''SELECT 1 FROM live_decisions
            WHERE parent IS NOT NULL AND parent NOT IN (SELECT id FROM live_decisions)''').fetchone())
        self.assertLess(student.db.execute('SELECT count(*) FROM live_decisions').fetchone()[0],12)

    async def test_old_similarity_index_is_retired_without_erasing_edges(self):
        student = await self.learner()
        db = student.db
        db.executemany("""INSERT INTO live_decisions(id,tick,scope,stream)
                           VALUES (?,?,'free','playground')""", ((i, i) for i in range(1, 4100)))
        db.executemany("INSERT INTO live_state_keys VALUES ('free',?,'key',?)",
                       [('old', 1), ('current', 4099)])
        db.execute("INSERT INTO live_edges VALUES ('free','old','left','next',1)")
        db.executemany("""INSERT INTO live_cue_models VALUES ('free','seen','left',?,1,?,?)""",
                       [('weak',1,1), ('strong',5,1), ('recent',1,4099)])
        retire_receipts(db)
        self.assertEqual(db.execute('SELECT state FROM live_state_keys').fetchall(), [('current',)])
        self.assertEqual(db.execute('SELECT state FROM live_edges').fetchall(), [('old',)])
        self.assertEqual({r[0] for r in db.execute('SELECT cue FROM live_cue_models')},
                         {'strong', 'recent'})

    def test_full_families_need_reuse_and_headroom_to_grow(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        lab = SensoryLab(db)
        lab.chunk_limit = 1
        lab.byte_rules[('byte:97', 'byte:98')] = 'chunk:0'
        lab.elastic = True
        lab.can_expand = False
        for _ in range(64):
            lab.observe(text='ab', checkpoint=False)
        self.assertEqual(lab.chunk_limit, 1)
        lab.can_expand = True
        for _ in range(64):
            lab.observe(text='x', checkpoint=False)
        self.assertEqual(lab.chunk_limit, 1)
        for _ in range(64):
            lab.observe(text='ab', checkpoint=False)
        self.assertEqual(lab.chunk_limit, 2)
        lab.checkpoint()
        self.assertEqual(SensoryLab(db).limits(), lab.limits())
