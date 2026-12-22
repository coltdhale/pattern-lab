"""Regression cases for delayed outcomes, memory boundaries and simulation."""
import sqlite3
from unittest import IsolatedAsyncioTestCase

from pattern_lab.associations import Associations
from pattern_lab.live import LiveEngine


class LiveDecisionTests(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.events = []
        self.engine = LiveEngine(self.db, Associations(self.db), self.publish)
        await self.engine.start()
        self.addAsyncCleanup(self.engine.stop)

    async def publish(self, event):
        self.events.append(event)

    async def choose(self, symbols, actions, **kwargs):
        event = await self.engine.submit(symbols=symbols, actions=actions, stream='lab', **kwargs)
        await self.engine.queue.join()
        return next(row for row in self.events if row['type'] == 'live_decision'
                    and row['decision_id'] == event['id'])

    async def test_feedback_after_restart_is_atomic_and_idempotent(self):
        first = await self.choose(['a'], ['one'])
        await self.choose(['b'], ['two'])
        await self.engine.stop()
        engine = LiveEngine(self.db, Associations(self.db), self.publish)
        ident = first['decision_id']
        with self.assertRaises(KeyError):
            await engine.feedback('other', ident, 1)
        self.db.execute("""CREATE TRIGGER fail_credit BEFORE INSERT ON live_events
            WHEN NEW.kind='live_feedback' BEGIN SELECT RAISE(ABORT, 'fail'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            await engine.feedback('lab', ident, 1)
        self.assertEqual(self.db.execute('SELECT count(*) FROM live_credit').fetchone()[0], 0)
        self.db.execute('DROP TRIGGER fail_credit')
        feedback = await engine.feedback('lab', ident, 1)
        self.assertEqual(feedback['action'], 'one')
        self.assertEqual(await engine.feedback('lab', ident, 1), feedback)
        with self.assertRaises(ValueError):
            await engine.feedback('lab', ident, -1)
        self.assertEqual(sum(e['type'] == 'live_feedback' for e in self.events), 1)

    async def test_reset_excludes_old_actions_from_skills(self):
        await self.choose(['old'], ['before'])
        await self.choose(['start'], ['go'], reset_context=True)
        end = await self.choose(['end'], ['finish'])
        await self.engine.feedback('lab', end['decision_id'], 1)
        skills = self.db.execute('SELECT action,child FROM live_skills ORDER BY id').fetchall()
        self.assertEqual(skills, [('finish', 0), ('go', 1)])
        self.assertEqual(self.engine.decisions.status()['transitions'], 1)

    async def test_dream_does_not_create_real_experience(self):
        decision = await self.choose(['a'], ['one', 'two'])
        await self.engine.feedback('lab', decision['decision_id'], -1)
        proposal = self.engine.decisions.world.dream()
        self.assertNotEqual(proposal['hypothetical_action'], decision['action'])
        self.assertEqual(self.db.execute('SELECT visits,rated FROM live_moves').fetchall(), [(1, 1)])
        self.assertIsNone(self.engine.decisions.world.dream())

    async def test_new_labels_can_reuse_a_rewarded_role(self):
        for x, y in [('a', 'b'), ('d', 'e')]:
            decision = await self.choose([x, y, x], [x], reset_context=True)
            await self.engine.feedback('lab', decision['decision_id'], 1)
        decision = await self.choose(['u', 'v', 'u'], ['u', 'v'], reset_context=True)
        self.assertEqual(decision['action'], 'u')
        self.assertIsNotNone(decision['role'])

    async def test_transform_forecasts_are_based_on_earlier_readings(self):
        for readings in ([.2, .3], [.5, .4]):
            decision = await self.choose(['a'], ['stay'], sensors=readings)
            if readings[0] == .2:
                self.assertEqual(decision['sensor_forecasts'], [])
        sums = [f for f in decision['sensor_forecasts']
                if f['op'] == 'add' and f['channel'] == 0]
        self.assertTrue(any(abs(f['prediction'] - .9) < 1e-8 for f in sums))
