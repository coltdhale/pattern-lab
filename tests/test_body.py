import json
import unittest

from pattern_lab import body
from pattern_lab.playground import Playground, create


class PhysicalBody(unittest.TestCase):
    def test_consumption_requires_a_carried_object_and_is_finite(self):
        state = create()
        body.install(state)
        world = Playground(state)
        self.assertNotIn('consume', world.menu())
        world.act('take')
        self.assertEqual(state['hand'], 'ration')
        for _ in range(3):
            self.assertEqual(world.act('consume'), ['consume', 'ration'])
        self.assertIsNone(world.act('consume'))
        self.assertEqual(state['body']['digestive'], 1.5)

    def test_restriction_and_control_have_same_inputs_before_attempt(self):
        state = create()
        body.install(state)
        state['items'].pop('ration')
        state['tile'] = state['items']['box']
        state['body']['energy'] = 0.2
        control = json.loads(json.dumps(state))
        control['body']['restricted'] = False
        original, other = Playground(state), Playground(control)
        self.assertEqual(original.observation(), other.observation())
        self.assertIsNone(original.act('take'))
        self.assertEqual(state['items']['box'], state['tile'])
        self.assertEqual(other.act('take'), ['holding', 'box'])

    def test_digestion_and_clock_survive_serialization(self):
        state = create()
        body.install(state)
        world = Playground(state)
        world.act('take')
        world.act('consume')
        state['body']['energy'] = 0.1
        copy = json.loads(json.dumps(state))
        world.advance(100)
        Playground(copy).advance(100)
        self.assertEqual(state, copy)
        self.assertAlmostEqual(state['body']['energy'], 0.25)
        self.assertAlmostEqual(state['body']['digestive'], 0.3)

    def test_different_energy_does_not_change_available_actions(self):
        state = create()
        body.install(state)
        state['hand'] = 'box'
        state['items'].pop('box')
        low = json.loads(json.dumps(state))
        low['body']['energy'] = 0.0
        self.assertEqual(Playground(state).menu(), Playground(low).menu())

    def test_material_effects_can_change_without_changing_action(self):
        state = create()
        body.install(state)
        physics = state['body']
        self.assertTrue(body.consume(physics, 'pellet'))
        self.assertEqual(physics['digestive'], 0.0)
        physics['nutrition']['ration'], physics['nutrition']['pellet'] = 0.0, 0.5
        self.assertTrue(body.consume(physics, 'pellet'))
        self.assertEqual(physics['digestive'], 0.5)
        self.assertTrue(body.consume(physics, 'ration'))
        self.assertEqual(physics['digestive'], 0.5)


class FeedbackInvariants(unittest.IsolatedAsyncioTestCase):
    async def test_body_energy_does_not_directly_change_existing_feedback(self):
        import sqlite3
        from pattern_lab.resident_worker import Student
        rewards = []
        for energy in (0.1, 0.9):
            db = sqlite3.connect(':memory:')
            student = Student(db)
            await student.engine.start()
            try:
                await student.decide(dict(stream='playground', symbols=['place'],
                                          sensors=[0.5, energy], actions=['wait']), [1, 100])
                result = await student.experience(None)
                rewards.append(result['reward'])
            finally:
                await student.engine.stop()
                db.close()
        self.assertEqual(rewards[0], rewards[1])


class IndependentConditions(unittest.TestCase):
    def test_external_recovery_does_not_depend_on_ingestion_or_tick_size(self):
        state = create()
        body.install(state, mode='independent')
        first = state['body']
        second = json.loads(json.dumps(first))
        body.consume(first, 'ration')
        body.advance(first, 1200)
        for tick in range(0, 1201, 10):
            body.advance(second, tick)
        self.assertAlmostEqual(first['energy'], second['energy'])
        self.assertAlmostEqual(first['digestive'], second['digestive'])

    def test_reversal_occurs_once(self):
        state = create()
        body.install(state, mode='reversal')
        model = state['body']
        body.advance(model, 900)
        body.advance(model, 905)
        self.assertEqual(model['nutrition']['pellet'], .5)


class TimedEffort(unittest.TestCase):
    def setUp(self):
        self.state = create()
        body.install(self.state, load_seed=3)
        self.world = Playground(self.state)
        self.physics = self.state['body']

    def test_matched_opportunity_preserves_inventory_without_consuming(self):
        fresh = create()
        fresh['hand'] = 'bell'
        del fresh['items']['bell']
        body.install(fresh, held='ration')
        self.assertEqual(fresh['hand'], 'ration')
        self.assertIn('bell', fresh['items'])
        self.assertNotIn('ration', fresh['items'])
        self.assertEqual(len(set(fresh['items'].values())), len(fresh['items']))
        self.assertEqual(fresh['body']['intakes'], [])
        self.assertEqual(fresh['body']['portions']['ration'], 3)
        self.assertIn('consume', Playground(fresh).menu())
        with self.assertRaises(ValueError):
            body.install(fresh, held='pellet')

    def test_same_menu_and_partial_lift_survives_snapshot(self):
        self.state['tile'] = self.state['items']['drum']
        self.physics['energy'] = self.physics['loads']['drum'] + .1
        control = json.loads(json.dumps(self.state))
        control['body']['restricted'] = False
        self.assertEqual(self.world.observation(), Playground(control).observation())
        self.assertEqual(Playground(control).act('take'), ['holding','drum'])
        self.assertIsNone(self.world.act('take'))
        self.world.advance(1)
        self.assertGreater(self.physics['effort']['progress'], 0)
        self.assertLess(self.physics['effort']['progress'], 1)
        restored = Playground(json.loads(json.dumps(self.state)))
        for sim in (self.world, restored):
            sim.advance(4)
            self.assertEqual(sim.act('take'), ['holding','drum'])
            self.assertIsNone(sim.s['body']['effort'])
        self.assertEqual(self.state, restored.s)

    def test_interrupt_or_finish_slow_loaded_movement(self):
        self.world.act('take')
        self.physics['energy'] = 0
        tile = self.state['tile']
        self.assertIsNone(self.world.act('east'))
        self.world.advance(4)
        self.assertEqual(tile, self.state['tile'])
        self.world.act('wait')
        self.assertIsNone(self.physics['effort'])
        self.assertIsNone(self.world.act('east'))
        self.world.advance(15)
        self.assertEqual(self.world.act('east')[0], 'position')
        self.assertEqual(self.state['hand'], 'ration')
        self.assertEqual(tile+1, self.state['tile'])

    def test_depleted_body_still_has_a_physical_recovery_path(self):
        self.physics['energy'] = 0
        self.assertIsNone(self.world.act('take'))
        self.assertEqual(self.world.act('consume'), ['consume','ration'])
        self.assertEqual(self.physics['energy'], 0)
        self.world.advance(60)
        self.assertGreater(self.physics['energy'], 0)
        self.assertEqual(self.physics['intakes'], [[0, .5]])
        self.assertEqual(self.physics['portions']['ration'], 2)

    def test_matched_doses_ignore_own_intake_and_apply_once_at_boundaries(self):
        state = create()
        body.install(state, elapsed=10, mode='independent', recovery=[[0,.5],[30,.5],[30,.5]])
        p = state['body']
        body.advance(p, 10)
        self.assertEqual(p['digestive'], .5)
        body.consume(p, 'ration')
        body.advance(p, 40)
        self.assertAlmostEqual(p['digestive'], 1.44)
        restored = json.loads(json.dumps(p))
        for _ in range(3):
            body.advance(restored, 40)
        self.assertEqual(restored, p)
        self.assertEqual(p['recovered'], 3)
        self.assertEqual(p['intakes'], [])
        with self.assertRaises(ValueError):
            body.install(state, mode='independent', recovery=[])

    def test_empty_recovery_recording_does_not_install_default_pulses(self):
        state = create()
        body.install(state, mode='independent', recovery=[])
        body.advance(state['body'], 1600)
        self.assertAlmostEqual(state['body']['energy'], .2)
        self.assertEqual(state['body']['recovered'], 0)


if __name__ == '__main__':
    unittest.main()
