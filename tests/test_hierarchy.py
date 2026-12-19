import random
import unittest

from examples.hierarchy_experiment import evaluate, experiment, pressure_experiment
from pattern_lab.hierarchy import Hierarchy


class HierarchyTests(unittest.TestCase):
    def test_duplicates_and_order_never_multiply_support(self):
        model = Hierarchy()
        for _ in range(20):
            model.learn(['b', 'a', 'a'], 0)
            model.learn(['a', 'b', 'b'], 1)
        self.assertEqual(len(model.candidates), 1)
        pair = next(iter(model.candidates.values()))
        counts = pair.outcomes.copy()
        model.learn(['a', 'a', 'b', 'b'], 1)
        self.assertEqual(pair.outcomes[1], counts[1] + 1)
        self.assertEqual(pair.outcomes[0], counts[0])

    def test_learned_dependency_survives_pressure_then_expires_safely(self):
        rng = random.Random(5)
        model = Hierarchy(limit=8, minimum=12, gain=1, stale_after=512)
        for _ in range(1000):
            x, y, w = [rng.randrange(2) for _ in range(3)]
            model.learn([f'x{x}', f'y{y}', f'w{w}'], x & y & w)
            self.assertLessEqual(len(model.candidates), model.limit)
            self.assert_valid_dependencies(model)

        self.assertGreater(model.stats['replaced'], 0)
        symbols = ['x1', 'y1', 'w1']
        probability, parent, _ = model.predict(symbols)
        self.assertGreater(probability, .95)
        children = set(model.definitions[parent]) & model.definitions.keys()
        self.assertTrue(children)
        self.assertNotIn(parent, model.activate(symbols, children)[1])
        self.assertEqual(model.predict(symbols[::-1])[1], parent)

        for _ in range(model.stale_after + model.limit):
            model.learn([], 0)
            self.assert_valid_dependencies(model)
        self.assertFalse(model.candidates)
        self.assertFalse(model.definitions)

    def assert_valid_dependencies(self, model):
        expanded = {}
        for name, parts in model.definitions.items():
            a, b = [expanded[p] if p.startswith('C') else {p} for p in parts]
            self.assertTrue(a.isdisjoint(b))
            expanded[name] = frozenset(a | b)
        self.assertEqual(len(expanded), len(set(expanded.values())))
        for key, rec in model.candidates.items():
            for part in rec.parts:
                if part.startswith('C'):
                    self.assertIn(part, expanded)
            if rec.name:
                self.assertEqual(expanded[rec.name], key)

    def test_full_table_recovers_and_adapts_with_one_off_noise(self):
        for limit in (4, 128):
            result = pressure_experiment(0, limit)
            self.assertEqual(result['prefilled'], limit)
            self.assertEqual(result['stats']['peak_records'], limit)
            self.assertGreater(result['stats']['replaced'], 0)
            self.assertGreaterEqual(result['stats']['retired'], 4)
            for phase in ('initial', 'reversed'):
                self.assertLess(result[phase]['bits_per_event'], .05)
                self.assertEqual(result[phase]['records'], 4)

    def test_wide_repeated_inputs_give_both_groups_a_chance(self):
        model = Hierarchy(limit=32, proposal_budget=32)
        groups = [[f'{bit}-{i}' for i in range(1000)] for bit in (0, 1)]
        for i in range(200):
            model.learn(groups[i % 2], i % 2)
        self.assertGreater(model.stats['sampled_steps'], 0)
        self.assertLess(model.predict(groups[0])[0], .05)
        self.assertGreater(model.predict(groups[1])[0], .95)
        self.assertEqual(len(model.definitions), 2)

    def test_frozen_structured_and_random_control(self):
        structured = experiment(0)
        control = experiment(0, independent=True)
        # Three binary channels admit only 12 distinct pairs and 8 triples.
        self.assertLessEqual(structured['peak_records'], 20)
        self.assertGreater(structured['nested_predictions'], 0)
        self.assertLess(structured['bits_per_event'], structured['disabled_bits'] - .1)
        self.assertGreater(control['bits_per_event'], .95)

    def test_disabled_loss_uses_baseline_for_both_outcomes(self):
        model = Hierarchy()
        for _ in range(100):
            model.learn(['a', 'b'], 0)
            model.learn(['c', 'd'], 1)
        result = evaluate(model, [(['a', 'b'], 0), (['c', 'd'], 1)])
        self.assertEqual(result['disabled_bits'], 1.0)
        self.assertLess(result['bits_per_event'], .05)
