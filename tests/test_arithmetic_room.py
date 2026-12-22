import random
import unittest

from examples.arithmetic_room import calibrate, panel, reader
from pattern_lab.relations import Value, apply


class ArithmeticTests(unittest.TestCase):
    def test_staged_discovery_and_dependency_removal(self):
        ports = list('abcdef')
        graph = calibrate(8, ports)
        predict = reader(graph)
        disabled = reader(graph, ('r1',))
        rng = random.Random(98)
        for _ in range(100):
            inputs, readings = panel(rng, ports, 90)
            self.assertEqual(predict(None, inputs), readings[-1])
            self.assertIsNone(disabled(None, inputs))

    def test_uncertain_denominator_bounds_and_unit_cancellation(self):
        a = Value('scalar', 'm', '', -4, 1)
        b = Value('scalar', 'm', '', 2, .5)
        ratio = apply('divide', a, b)
        self.assertEqual((ratio.unit, ratio.data), ('', -2))
        self.assertGreaterEqual(ratio.error_bound, abs(-5/1.5 + 2))
        self.assertTrue(apply('divide', a, Value('scalar', 'm', '', 1, 1)).reason)
        self.assertTrue(apply('multiply', a, b).reason)
        scaled = apply('multiply', a, Value('scalar', '', '', -3, .5))
        self.assertEqual((scaled.data, scaled.unit, scaled.error_bound), (12, 'm', 5.5))

    def test_context_chooses_by_outcomes_and_abstains_on_ambiguity(self):
        from pattern_lab.relation_graph import ContextualReadout, Definition, RelationGraph

        graph = RelationGraph()
        ports = (('input', 'a'), ('input', 'b'))
        graph.add(Definition('one', 'multiply', ports))
        graph.add(Definition('two', 'add', ports))
        router = ContextualReadout(graph)
        def number(n):
            return Value('scalar', '', '', n)
        inputs = {'a': number(2), 'b': number(2)}
        router.observe('p', inputs, number(4))
        self.assertIsNone(router.select('p'))
        inputs['b'] = number(3)
        router.observe('p', inputs, number(6))
        router.observe('q', inputs, number(5))
        self.assertEqual(router.predict('p', inputs).data, 6)
        self.assertEqual(router.predict('q', inputs).data, 5)
        self.assertIsNone(router.predict('new', inputs).data)
