import unittest
from collections import Counter
from examples.transfer_experiment import GLYPHS, pairs, run


class TransferBenchmarkTests(unittest.TestCase):
    def test_splits_cover_balanced_ordered_pairs(self):
        universe = {(i, j) for i in range(8) for j in range(8) if i != j}
        for seed in range(5):
            for kind in ('ordered', 'strict'):
                train, validation, test = map(set, pairs(seed, kind))
                self.assertEqual([len(train), len(validation), len(test)], [32, 8, 16])
                self.assertEqual(train | validation | test, universe)
                for group in (train, validation, test):
                    for position in (0, 1):
                        self.assertEqual(set(Counter(p[position] for p in group).values()), {len(group) // 8})
                reverse = {(b, a) for a, b in test}
                self.assertTrue(reverse <= (train if kind == 'ordered' else test))

    def test_distinct_glyphs_and_reproducible_baseline(self):
        self.assertEqual(len(set(GLYPHS)), 8)
        result = run(0, 'strict')
        self.assertEqual(result, run(0, 'strict'))
        self.assertEqual(result['total'], 320)
        self.assertEqual(result['correct'], 0)
        self.assertIsNotNone(result['first_failure'])


if __name__ == '__main__':
    unittest.main()

class GroundingTests(unittest.TestCase):
    def test_reverse_convention_and_frozen_inference(self):
        from copy import deepcopy
        from pattern_lab.transfer import GroundedDescriptions
        lab = GroundedDescriptions()
        left = '\n'.join(GLYPHS[0])
        right = '\n'.join(GLYPHS[1])
        for _ in range(3):
            lab.observe(left, 'one')
            lab.observe(right, 'two')
        scene = '\n'.join(a + '.' + b for a, b in zip(GLYPHS[0], GLYPHS[1]))
        lab.observe(scene, 'two one')
        state = deepcopy(lab.__dict__)
        self.assertEqual(lab.predict(scene), 'two one')
        self.assertEqual(lab.__dict__['links'], state['links'])
        self.assertEqual(lab.models.banks, state['models'].banks)
        first_id = next(iter(lab.links))
        self.assertIsNone(lab.predict(scene, disabled={first_id}))
        self.assertEqual(lab.predict(scene), 'two one')
