import itertools
import unittest
from copy import deepcopy
from pattern_lab.composition import Composition


class CompositionTests(unittest.TestCase):
    def test_children_depend_on_parents_and_frozen_state(self):
        model = Composition(minimum=12, gain=2)
        cases = list(itertools.product((0, 1), repeat=3))
        def features(bits, context):
            return [f'{i}:{v}' for i, v in enumerate(bits)] + [context]
        for _ in range(80):
            for bits in cases:
                model.learn(features(bits, 'old'), sum(bits) % 2)
        state = deepcopy(model.__dict__)
        score = lambda disabled: sum(
            (model.predict(features(bits, 'new'), disabled) >= .5) == bool(sum(bits)%2)
            for bits in cases)
        self.assertEqual(score(()), 8)
        self.assertEqual(score(model.parents), 4)
        self.assertEqual(model.__dict__, state)
        self.assertTrue(any(record['active'] for record in model.children.values()))
        self.assertTrue(all(parent in model.parents for parent, _ in model.children))
        self.assertLessEqual(len(model.parents), model.parent_limit)
        self.assertLessEqual(len(model.children), model.child_limit)
