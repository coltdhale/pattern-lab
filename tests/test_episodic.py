import sqlite3
import unittest

from pattern_lab.episodic import EpisodicMemory


class EpisodicMemoryTests(unittest.TestCase):
    def test_prediction_pools_the_same_destination_despite_sensor_drift(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        memory = EpisodicMemory(db)
        for i in range(12):
            memory.record(2*i, dict(stream='s', sensors=[0,0,i/12]), i)
            memory.record(2*i+1, dict(stream='s', sensors=[0,1,i/12]), i+1)
            memory.link(2*i,'hidden' if i<8 else 'go',2*i+1)
        item = dict(stream='s', sensors=[0,0,.7], actions=['go'])
        self.assertEqual(memory.predict(item, budget=1), [('go', '[0, 1]', 4)])

    def test_cross_role_retrieval_is_prior_experience_and_survives_restore(self):
        db = sqlite3.connect(':memory:')
        memory = EpisodicMemory(db)
        memory.record(1, dict(stream='explore', symbols=['here/rope'], sensors=[0.25]), 1.0)
        memory.record(2, dict(stream='explore', symbols=['here/box'], sensors=[0.75]), 2.0)
        memory.link(1, 'move', 2)
        image = db.serialize()
        copy = sqlite3.connect(':memory:')
        copy.deserialize(image)
        results = EpisodicMemory(copy).recall(['wanted/rope'])
        self.assertEqual([row['id'] for row in results], [1])
        self.assertEqual(results[0]['sensors'], [0.25])
        self.assertEqual(results[0]['stream'], 'explore')
        self.assertEqual(results[0]['transitions'][0]['action'], 'move')
        self.assertEqual(results[0]['transitions'][0]['symbols'], ['here/box'])
        copy.close()
        db.close()


class OnlineRecallTests(unittest.IsolatedAsyncioTestCase):
    async def test_records_prior_observation_without_changing_reference(self):
        from pattern_lab.resident_worker import Student
        db = sqlite3.connect(':memory:')
        student = Student(db, 'recall')
        await student.engine.start()
        try:
            await student.decide(dict(stream='playground', symbols=['here/rope'],
                                      sensors=[0.25], actions=['wait']), [1, 100])
            await student.experience(None)
            self.assertEqual(student.episodic.recall(['wanted/rope'])[0]['sensors'], [0.25])
            await student.decide(dict(stream='playground', symbols=['wanted/rope'],
                                      sensors=[0.5], actions=['wait']), [2, 101])
            await student.experience(None)
            self.assertEqual(db.execute('select count(*) from episode_observations').fetchone()[0], 2)
            self.assertEqual(db.execute('select action from episode_transitions').fetchall(), [('wait',)])
        finally:
            await student.engine.stop()
            db.close()

    def test_duplicate_evidence_is_not_counted_twice(self):
        db = sqlite3.connect(':memory:')
        memory = EpisodicMemory(db)
        event = dict(stream='a', symbols=['here/x', 'here/x'])
        memory.record(1, event, 1.0)
        memory.record(1, event, 1.0)
        memory.record(1, dict(stream='a', symbols=['here/other']), 1.0)
        self.assertEqual(db.execute('select count(*) from episode_terms').fetchone()[0], 1)
        self.assertEqual(memory.recall(['wanted/other']), [])
        self.assertEqual(len(memory.recall(['wanted/x'])), 1)
        db.close()

    def test_repeated_current_role_does_not_hide_a_different_role(self):
        db = sqlite3.connect(':memory:')
        memory = EpisodicMemory(db)
        memory.record(1, dict(stream='a', symbols=['here/rope']), 1)
        for ident in range(2, 100):
            memory.record(ident, dict(stream='a', symbols=['wanted/rope']), ident)
        self.assertIn(1, [r['id'] for r in memory.recall(['wanted/rope'], limit=4)])
        db.close()

class ProspectiveTests(unittest.TestCase):
    def test_only_observed_directed_paths_with_available_first_step(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        memory = EpisodicMemory(db)
        for i in range(3):
            memory.record(i, dict(stream='play', sensors=[i/2, 0],
                                  symbols=['seen/a'] if i == 2 else []), i)
        memory.link(0, 'x', 1)
        memory.link(1, 'y', 2)
        frame = dict(stream='play', goal='test', symbols=['query/a'], sensors=[0,0], actions=['x'])
        self.assertEqual(memory.routes(frame)[0]['actions'], ['x','y'])
        self.assertFalse(memory.routes(dict(frame, actions=['y'])))
        self.assertFalse(memory.routes(dict(frame, goal=None)))

    def test_pending_evidence_rehydrates_and_expires(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        memory = EpisodicMemory(db)
        memory.record(1, dict(stream='s', symbols=['seen/a']), 1)
        item = dict(stream='s', goal='g', symbols=['query/a'])
        plan = dict(evidence=1, actions=['move'])
        self.assertFalse(memory.commitment(item, [plan])['continued'])
        restored = EpisodicMemory(db)
        routes = [dict(evidence=2, actions=['other']), plan]
        self.assertTrue(restored.commitment(item, routes)['continued'])
        self.assertEqual(routes[0], plan)
        restored.commitment(dict(stream='s'), [])
        self.assertFalse(restored.commitment(item, [plan])['continued'])
