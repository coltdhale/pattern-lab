"""Online arithmetic discovery on earlier observations only."""
import sqlite3
from unittest import TestCase

from pattern_lab.live_arithmetic import LiveArithmetic, complexity, expression


class LiveArithmeticTests(TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.model = LiveArithmetic(self.db, capacity=16)

    def issue(self, sensors, action='observe'):
        forecasts = self.model.forecast(action, sensors, budget=16)
        return dict(action=action, sensors=sensors, transforms=forecasts)

    def test_unsupervised_intermediate_can_become_a_recursive_operand_after_restart(self):
        first = self.issue([.2])
        self.assertFalse(any(row[-1] > 0 for row in first['transforms']))
        # The only observed result is x*x + x. No sample labels the product.
        self.model.resolve(first, [.24])
        self.model = LiveArithmetic(self.db, capacity=16)
        second = self.issue([.24])
        product = expression('multiply', 0, 0)
        parent = expression('add', product, 0)
        grandchild = expression('multiply', parent, 0)
        forecasts = {(op, left, right): (value, gain)
                     for _, op, left, right, value, gain in second['transforms']}
        self.assertGreater(forecasts[parent][1], 0)
        self.assertAlmostEqual(forecasts[parent][0], .24**2 + .24)
        self.assertAlmostEqual(forecasts[grandchild][0], (.24**2 + .24) * .24)
        self.assertEqual(forecasts[grandchild][1], 0)
        self.assertFalse(any(row[-1] > 0 for row in self.issue([.24], 'other')['transforms']))

    def test_invalid_division_is_skipped_and_intermediate_range_is_unrestricted(self):
        first = self.issue([.8])
        doubled = expression('add', 0, 0)
        tree = expression('subtract', doubled, 0)
        forecasts = {(op, left, right): value for _, op, left, right, value, _ in first['transforms']}
        self.assertAlmostEqual(forecasts[tree], .8)
        at_zero = self.issue([0.])
        self.assertFalse(any(op == 'divide' and right == 0
                             for _, op, _, right, _, _ in at_zero['transforms']))

    def test_no_future_scoring_across_width_change_and_bounded_retention(self):
        prior = self.issue([.2, .3])
        self.assertEqual(self.model.resolve(prior, [.1]), [])
        self.assertEqual(self.db.execute('SELECT count(*) FROM live_compositions').fetchone()[0], 0)
        self.model.resolve(prior, [.34, .7])
        sizes = self.db.execute('SELECT count(*) FROM live_compositions GROUP BY channel').fetchall()
        self.assertEqual(len(sizes), 2)
        self.assertTrue(all(0 < n <= self.model.capacity for (n,) in sizes))
        trees = self.issue([.34, .7])['transforms']
        self.assertTrue(all(complexity((op, a, b)) <= 16 for _, op, a, b, _, _ in trees))
