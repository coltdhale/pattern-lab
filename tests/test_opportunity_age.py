"""Disposable menus with arbitrary names. No garden-specific learning rules."""
import sqlite3
import unittest

from pattern_lab.opportunity_age import OpportunityAge


class OpportunityTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.age = OpportunityAge(self.db)

    def visit(self, site, t, controls, choice):
        result = self.age.observe(site, controls, t, t)
        self.age.record(choice)
        return result

    def test_short_exposure_transfers_but_does_not_count_against_later_trials(self):
        self.visit('x', 0, ['a'], 'a')
        self.assertFalse(self.visit('x', 2, ['b'], 'b'))
        self.visit('x', 4, ['a'], 'a')
        self.visit('y', 5, ['a'], 'a')
        self.assertEqual(self.visit('y', 7, ['b', 'c'], 'c'), {'b': 1.})
        self.age = OpportunityAge(self.db)
        self.assertFalse(self.visit('y', 20, ['b'], 'b'))
        self.assertEqual(self.age.ages['b'], 15)

    def test_absence_elsewhere_and_reset_do_not_count_as_loss(self):
        self.visit('x', 0, ['a'], 'a')
        self.visit('x', 2, ['b'], 'b')
        self.visit('y', 4, ['a'], 'a')
        self.age.reset()
        self.visit('x', 6, ['a'], 'a')
        self.assertFalse(self.visit('x', 8, ['b'], 'b'))
        self.assertFalse(self.db.execute('SELECT * FROM opportunity_windows').fetchall())

    def test_persistent_control_retains_exploration(self):
        self.visit('x', 0, ['a'], 'a')
        self.visit('x', 2, ['b'], 'b')
        self.assertEqual(self.visit('x', 3, ['b'], 'b')['b'], 0.)
