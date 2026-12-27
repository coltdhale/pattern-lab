"""The farm supplies physical outcomes. Only observed experience earns votes."""
import json
import unittest

from pattern_lab import farm
from pattern_lab.playground import Playground, create, HALF_DAY
from pattern_lab.self_direction import Consequences


class Ecology(unittest.TestCase):
    def setUp(self):
        self.world = Playground(create())
        farm.install(self.world.s,0)
        self.farm = self.world.s['farm']

    def test_choice_is_voluntary_and_farm_is_opt_in(self):
        standard = Playground(create())
        self.assertNotIn('plant', standard.menu())
        self.assertIn('plant', self.world.menu())
        self.assertIn('water', self.world.menu())
        self.assertNotIn('harvest', self.world.menu())
        self.assertNotIn('goal', self.world.observation())
        self.world.act('north')
        self.assertNotIn('plant', self.world.menu())
        self.assertNotIn('stage/empty', self.world.observation()['symbols'])
        with self.assertRaises(ValueError):
            self.world.act('water')

    def test_growth_while_away_survives_resume(self):
        for action in ['plant','water','water','north']:
            self.world.act(action)
        state = json.loads(json.dumps(self.world.s))
        other = Playground(state)
        for t in range(0,25,2):
            self.world.advance(t)
        other.advance(24)
        self.assertEqual(self.world.s,other.s)
        other.act('south')
        self.assertIn('stage/ripe',other.observation()['symbols'])
        other.act('harvest')
        self.assertEqual(other.consequence,dict(site='9',value=1))
        self.assertEqual(other.s['farm']['food'],2)
        self.assertEqual(other.s['farm']['returned'],1)
        self.assertNotIn('harvest',other.menu())
        self.assertIn('plant',other.menu())
        other.act('wait')
        self.assertIsNone(other.consequence)

    def test_early_harvest_and_night(self):
        self.world.advance(HALF_DAY)
        self.world.act('water')
        self.world.act('plant')
        self.assertIsNone(self.world.consequence['value'])
        self.world.advance(HALF_DAY+24)
        self.assertEqual(self.farm['beds']['9']['growth'],0)
        self.world.act('harvest')
        self.assertEqual(self.world.consequence['value'],-1)
        self.assertEqual(self.farm['failures'],1)
        self.assertEqual(self.farm['food'],0)
        self.world.act('plant')
        self.world.advance(1200)
        self.assertTrue(self.farm['beds']['9']['lost'])
        self.assertLessEqual(self.farm['water'],farm.CAPACITY)
        self.assertLessEqual(self.farm['seeds'],farm.CAPACITY)


class DelayedFeedback(unittest.TestCase):
    def test_direct_observations_survive_many_derived_comparisons(self):
        memory = Consequences({})
        symbols = [f'z{i}/example' for i in range(16)]
        memory.predict(dict(symbols=symbols), ['first'])
        cues = {json.loads(name)[1] for name in memory.issued['first']}
        self.assertTrue(set(symbols) <= cues)
        self.assertEqual(len(cues), 64)
        memory.record('first', dict(site='p', value=1))
        memory.predict(dict(symbols=symbols), ['first'])
        later = {json.loads(name)[1] for name in memory.issued['first']}
        self.assertTrue(set(symbols) <= later)
        self.assertNotEqual(cues, later)

    def test_final_evidence_is_scored_even_after_a_long_history(self):
        memory = Consequences({})
        for i in range(10):
            memory.predict(dict(symbols=[f'f{j}/{i}' for j in range(64)]), ['try'])
            memory.record('try', dict(site='p', value=None))
        self.assertEqual(len(memory.open['p']), 512)
        memory.predict(dict(symbols=['late/observation']), ['finish'])
        memory.record('finish', dict(site='p', value=1))
        self.assertIn(('finish','late/observation'), [tuple(json.loads(k)) for k in memory.stats])
        self.assertFalse(memory.open)

    def test_separate_projects_and_no_credit_for_unobserved_actions(self):
        memory = {}
        book = Consequences(memory)
        for project, symbol in [('one','signal/A'),('two','signal/B')]:
            book.predict(dict(symbols=[symbol]),['x','y'])
            book.record('x',dict(site=project,value=None))
            book.record('x',dict(site=project,value=None))
        self.assertFalse(book.stats)
        restored = Consequences(json.loads(json.dumps(memory)))
        restored.predict(dict(symbols=['signal/C']),['z'])
        report = restored.record('z',dict(site='two',value=1))
        self.assertEqual(report['delayed_credits'],2)
        self.assertEqual(list(restored.open),['one'])
        self.assertEqual({tuple(json.loads(k)) for k in restored.stats},
                         {('x','signal/B'),('z','signal/C')})
        self.assertTrue(all(row[1]==1 for row in restored.stats.values()))
        self.assertEqual(restored.summary()['voting'],0)

    def test_opposite_evidence_can_reverse_preference(self):
        book = Consequences({})
        for outcome,sign in [(1,1),(-1,-1)]:
            for _ in range(20):
                book.predict(dict(symbols=['signal/M']),['x','y'])
                book.record('x',dict(site='p',value=outcome))
            book.predict(dict(symbols=['signal/M']),['x','y'])
            self.assertGreater(sign*book.votes['x'],0)
            self.assertEqual(book.votes['y'],0)


class ObservedFarm(unittest.TestCase):
    def test_observed_mode_exposes_material_effects_without_site_or_signed_grade(self):
        sim = Playground(create())
        farm.install(sim.s, 0)
        sim.s['farm']['observed_only'] = True
        self.assertFalse(any(s.startswith('site/') for s in sim.observation()['symbols']))
        for action in ('plant','harvest','plant','water','water'):
            effect = sim.act(action)
            self.assertIsNone(sim.consequence)
            self.assertEqual(len(effect), 4)
            if action == 'harvest':
                self.assertEqual(effect[-1], 0)
        sim.advance(24)
        self.assertEqual(sim.act('harvest')[-1], 2)
        self.assertIsNone(sim.consequence)

    def test_timing_hypotheses_use_only_previous_local_actions_across_restore(self):
        from pattern_lab.self_direction import ContextBank
        state = {}
        bank = ContextBank(state, timed=True)
        item = dict(stream='s', sensors=[0., 1.], timing=dict(active=1))
        bank.prepare(item, ['xyz', 'other'])
        self.assertFalse(any(k.startswith('elapsed/') for k in bank.fields))
        bank.learn('xyz', None, dict(correct=None))
        later = dict(item, timing=dict(active=10))
        restored = ContextBank(json.loads(json.dumps(state)), timed=True)
        restored.prepare(dict(later, sensors=[1., 1.]), ['other'])
        self.assertNotIn('elapsed/xyz', restored.fields)
        restored.prepare(later, ['other'])
        self.assertEqual(restored.fields['elapsed/xyz'], 3)
        self.assertNotIn('elapsed/other', restored.fields)
        before = ContextBank(state)
        before.prepare(later, ['other'])
        self.assertNotIn('elapsed/xyz', before.fields)
