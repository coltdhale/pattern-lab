import unittest
from pattern_lab.relations import Value, apply, RelationDiscovery


def number(n, unit='count'):
    return Value('scalar', unit, '', n)


class RelationTests(unittest.TestCase):
    def test_units_unknown_and_signed_operations(self):
        self.assertEqual(apply('subtract', number(3), number(5)).data, -2)
        self.assertEqual(apply('add', number(3), number(5)).data, 8)
        self.assertEqual(apply('add', number(3), number(5, 'seconds')).kind, 'unknown')
        self.assertEqual(apply('add', Value('symbol', '', '', 3), number(2)).kind, 'unknown')
        self.assertEqual(apply('same', Value('symbol', 'ids', '', 'a'), Value('symbol', 'ids', '', 'a')).data, True)

    def test_learns_sum_then_predicts_unseen_values(self):
        model = RelationDiscovery()
        self.assertEqual(model.predict(number(1), number(2)).kind, 'unknown')
        for i in range(40):
            a, b = i % 7, (i * 3) % 11
            model.observe(number(a), number(b), number(a+b))
        self.assertEqual(model.selected, 'add')
        self.assertEqual(model.predict(number(31), number(-4)).data, 27)


class GraphTests(unittest.TestCase):
    def test_composition_mask_and_delayed_feedback(self):
        from pattern_lab.relation_graph import Definition, RelationGraph
        graph = RelationGraph()
        graph.add(Definition('sum', 'add', (('input', 'a'), ('input', 'b'))))
        graph.add(Definition('remaining', 'subtract', (('input', 'capacity'), ('model', 'sum'))))
        inputs = {'a': number(3), 'b': number(2), 'capacity': number(8)}
        answer, trace = graph.evaluate('remaining', inputs)
        self.assertEqual(answer.data, 3)
        self.assertEqual([name for name, _ in trace], ['sum', 'remaining'])
        self.assertEqual(graph.evaluate('remaining', inputs, disabled=['sum'])[0].kind, 'unknown')
        self.assertEqual(graph.issue('one', 'remaining', inputs).data, 3)
        self.assertTrue(graph.resolve('one', number(3)))
        self.assertTrue(graph.resolve('one', number(3)))
        with self.assertRaises(ValueError):
            graph.resolve('one', number(4))
        self.assertEqual(graph.evaluate('remaining', inputs)[0].data, 3)

    def test_invalid_dependencies_and_forecast_retries(self):
        from pattern_lab.relation_graph import Definition, RelationGraph
        graph = RelationGraph(pending_limit=1)
        with self.assertRaises(ValueError):
            graph.add(Definition('loop', 'abs', (('model', 'loop'),)))
        graph.add(Definition('m', 'abs', (('input', 'x'),)))
        graph.issue('a', 'm', {'x': number(-3)})
        graph.issue('a', 'm', {'x': number(-3)})
        with self.assertRaises(ValueError):
            graph.issue('a', 'm', {'x': number(-4)})
        with self.assertRaises(ValueError):
            graph.issue('b', 'm', {'x': number(-3)})

    def test_receipt_limit_never_forgets_old_feedback(self):
        from pattern_lab.relation_graph import Definition, RelationGraph
        graph = RelationGraph(receipt_limit=1)
        graph.add(Definition('m', 'abs', (('input', 'x'),)))
        graph.issue('a', 'm', {'x': number(-3)})
        graph.resolve('a', number(3))
        with self.assertRaises(ValueError):
            graph.issue('b', 'm', {'x': number(-3)})
        self.assertTrue(graph.resolve('a', number(3)))


class DelayedTests(unittest.TestCase):
    def test_out_of_order_feedback_keeps_issued_forecast_and_retries_safe(self):
        from pattern_lab.relations import DelayedDiscovery
        model = DelayedDiscovery(minimum=1)
        for i in range(5):
            model.issue(str(i), number(i), number(2))
            model.resolve(str(i), number(i+2))
        old = model.issue('old', number(4), number(3))
        model.issue('other', number(1), number(4))
        model.resolve('other', number(-3))
        self.assertTrue(model.resolve('old', number(7)))
        self.assertEqual(old.data, 7)
        count = model.learner.count
        self.assertTrue(model.resolve('old', number(7)))
        self.assertEqual(model.learner.count, count)
        with self.assertRaises(ValueError):
            model.resolve('old', number(8))
