"""Small controls for route evidence and per-field observations."""
import json
import unittest

from pattern_lab.self_study import field_forecasts, supported_paths


class StudyBalance(unittest.TestCase):
    def test_supported_detour_beats_a_rare_shortcut(self):
        graph = {'a': {'shortcut': {'outcomes': {'c': .1}},
                       'first': {'outcomes': {'b': .9}}},
                 'b': {'back': {'outcomes': {'a': .99}}, 'second': {'outcomes': {'c': .8}}}}
        paths, support = supported_paths(graph, 'a', 8)
        self.assertEqual(paths['c'], ('first','second'))
        self.assertAlmostEqual(support['c'], .9*.8*.9**2)
        self.assertEqual(paths['a'], ())

    def test_route_budget_and_unreachable_sites(self):
        graph = {'a': {'go': {'outcomes': {'b': .5, 'c': .9, 'd': 0.}}}}
        self.assertEqual(set(supported_paths(graph, 'a', 1)[0]), {'a', 'c'})
        self.assertNotIn('d', supported_paths(graph, 'a', 8)[0])

    def test_different_cues_for_different_numeric_fields(self):
        rows = [dict(scene=[a,b], effect=json.dumps(['event', x, y]))
                for a,x in [('red',0),('blue',3)] for b,y in [('wide',5),('thin',0)]]
        joint = {row['effect']: .25 for row in rows}
        self.assertEqual(field_forecasts(rows, ['red','thin'], joint), [[1,0.,1.],[2,0.,1.]])
        self.assertEqual(field_forecasts(rows, ['blue','wide'], joint), [[1,3.,1.],[2,5.,1.]])

    def test_sparse_or_non_numeric_examples_preserve_joint_forecast(self):
        rows = [dict(scene=[str(i)], effect=json.dumps(['event', i])) for i in range(5)]
        joint = {'["event",2]': .5, 'null': .5}
        self.assertEqual(field_forecasts(rows, ['1'], joint), [[1,2.,.5]])
        self.assertEqual(field_forecasts([], [], {}), [])
