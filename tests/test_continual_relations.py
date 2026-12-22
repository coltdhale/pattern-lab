import unittest
from examples.continual_relations import run
from pattern_lab.continual_relations import ContinualRelations
from pattern_lab.relations import Value


class ContinualTests(unittest.TestCase):
    def test_return_reuses_same_revision_and_compound_control_solves(self):
        blocks = run(701)['blocks']
        self.assertTrue(all(b['scores']['continuing']['frozen'] == 64 for b in blocks))
        self.assertEqual(blocks[1]['depth_two']['frozen'], 64)
        self.assertEqual(blocks[0]['active'], blocks[-1]['active'])
        self.assertEqual(blocks[-1]['definitions'], blocks[-2]['definitions'])

    def test_bad_feedback_can_be_retried_without_double_counting(self):
        learner = ContinualRelations(['a','b'])
        x = Value('scalar','items','',3)
        learner.issue({'a':x, 'b':x})
        with self.assertRaises(ValueError):
            learner.resolve(Value('symbol','','','?'))
        learner.resolve(x)
        with self.assertRaises(ValueError):
            learner.resolve(x)
