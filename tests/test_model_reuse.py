import unittest
from itertools import product

from pattern_lab.model_reuse import ModelReuse
from pattern_lab.transition_policy import ContextModel


class ReuseTests(unittest.TestCase):
    def test_combine_retire_and_recover(self):
        models = [ContextModel(5, pair) for pair in ((0, 1), (2, 3))]
        learner = ModelReuse(5, models, window=32)
        for fields in ((0, 1, 2, 3), (4,), (2, 3)):
            for state in product(range(2), repeat=5):
                learner.observe(state, tuple(state[i] for i in fields))
            self.assertEqual({i for p in learner.selected for i in p}, set(fields))
            for state in product(range(2), repeat=5):
                self.assertEqual(learner.predict(state), tuple(state[i] for i in fields))
            if len(fields) == 4:
                self.assertEqual(len(learner.selected), 2)

    def test_unknown_projection_and_revised_feedback(self):
        learner = ModelReuse(2)
        self.assertIsNone(learner.predict((0, 1)))
        learner.observe((0, 1), 'one')
        learner.observe((0, 1), 'two')
        self.assertEqual(learner.predict((0, 1)), 'two')
        with self.assertRaises(ValueError):
            learner.observe((1,), 'three')
