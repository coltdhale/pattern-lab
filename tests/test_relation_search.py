import random
import unittest
from pattern_lab.relation_graph import RelationGraph
from pattern_lab.relation_search import ExpressionSearch
from pattern_lab.relations import Value


def number(x):
    return Value('scalar', 'items', '', x)


class SearchTests(unittest.TestCase):
    def test_duplicate_sensor_ambiguity_resolved_by_new_evidence(self):
        rng = random.Random(3)
        graph = RelationGraph()
        learner = ExpressionSearch(graph, ['a', 'b', 'c'], 'r')
        for i in range(128):
            a, b = rng.randrange(100), rng.randrange(100)
            c = b if i < 64 else rng.randrange(100)
            if 'r' in graph.definitions:
                break
            learner.issue(dict(a=number(a), b=number(b), c=number(c)))
            learner.resolve(number(a-b))
            if i < 64:
                self.assertIsNone(learner.candidate)
        self.assertEqual(graph.definitions['r'].arguments, (('input', 'a'), ('input', 'b')))

    def test_opposite_rule_in_confirmation_window(self):
        graph = RelationGraph()
        learner = ExpressionSearch(graph, ['a', 'b'], 'r')
        rng = random.Random(4)
        for _ in range(128):
            a,b = rng.randrange(100), rng.randrange(100)
            confirming = learner.candidate is not None
            learner.issue(dict(a=number(a), b=number(b)))
            learner.resolve(number(a-b if confirming else a+b))
        self.assertFalse(graph.definitions)

    def test_unlabeled_equation_masks_and_future_evidence(self):
        from pattern_lab.relation_search import EquationSearch
        learner = EquationSearch(['x', 'y', 'z'])
        for i in range(8):
            learner.observe(dict(x=number(i+1), y=number(2*i+1), z=number(3*i+2)))
        self.assertIsNotNone(learner.candidate)
        visible = dict(x=number(2), y=number(3))
        self.assertIsNone(learner.predict('z', visible).data)
        with self.assertRaises(ValueError):
            learner.issue_check('z', dict(visible, z=number(5)))
        for i in range(32):
            vals = dict(x=number(i+1), y=number(2*i+1), z=number(3*i+2))
            masked = 'xyz'[i%3]
            target = vals.pop(masked)
            learner.issue_check(masked, vals)
            learner.resolve(target)
        self.assertEqual(learner.predict('y', dict(x=number(3), z=number(1))).data, -2)
