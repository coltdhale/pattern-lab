import unittest

from pattern_lab.policy import ActionValues
from pattern_lab.transition_policy import TransitionPolicy


class PlanningTests(unittest.TestCase):
    def test_checkpoint_isolates_comparison_arms(self):
        source = ActionValues(('x', 'y'))
        source.update(('s',), 'x', 1)
        snapshot = source.snapshot()
        a = ActionValues.restore(snapshot)
        b = ActionValues.restore(snapshot)
        a.update(('s',), 'x', -1)
        self.assertEqual(source.values(('s',)), b.values(('s',)))
        self.assertNotEqual(a.values(('s',)), b.values(('s',)))
        source.update(('s',), 'x', -1)
        self.assertNotEqual(source.values(('s',)), b.values(('s',)))

    def test_replan_from_consequences(self):
        policy = TransitionPolicy(('x', 'y', 'z'), 7)
        for context in ('a', 'b'):
            policy.observe((1,context), 'x', 0, (2,context))
            policy.observe((1,context), 'y', 0, (0,context))
            policy.observe((2,context), 'z', 1, None)
        policy.observe((4,'a'), 'x', 0, (4,'b'))
        policy.observe((4,'a'), 'y', 0, (4,'c'))
        self.assertEqual(policy.choose((1,'b'), False).action, 'x')
        policy.observe((1,'a'), 'x', 0, (0,'a'))
        self.assertEqual(policy.choose((1,'b'), False).action, 'y')
        self.assertEqual(policy.edges[(4,'a'),'x'], (4,'b'))
        policy.observe((1,'b'), 'y', -1, None)
        self.assertEqual(policy.choose((1,'b'), False).action, 'y')

    def test_remapping_preserves_recently_learned_effects(self):
        policy = TransitionPolicy(('a', 'b'), 3)
        for start, offset in [(1, 1), (2, 1), (5, -1)]:
            policy.observe((start,), 'a', 0, (start + offset,))
            policy.observe((start,), 'b', 0, (start - offset,))
        policy.observe((1,), 'a', 0, (0,))
        self.assertEqual(policy.edges[(2,), 'a'], (1,))
        self.assertEqual(policy.edges[(5,), 'a'], (4,))
        policy.observe((5,), 'a', 0, (4,))
        self.assertEqual(policy.remappings, 1)
        # A second change can undo the first without a reset.
        policy.observe((2,), 'a', 0, (3,))
        self.assertEqual(policy.edges[(1,), 'a'], (2,))
        self.assertEqual(policy.edges[(5,), 'a'], (6,))

    def test_boundary_does_not_trigger_exchange(self):
        policy = TransitionPolicy(('a', 'b'), 4)
        policy.observe((1,), 'a', 0, (1,))
        policy.observe((1,), 'b', 0, (2,))
        policy.observe((1,), 'a', 0, (2,))
        self.assertEqual(policy.remappings, 0)


class AdaptiveTests(unittest.TestCase):
    def test_selects_from_pre_update_errors_and_can_switch_back(self):
        from pattern_lab.transition_policy import AdaptivePlanner
        source = TransitionPolicy(('a', 'b'), 5)
        for group in ('x', 'y', 'z'):
            for n in (1, 2):
                source.observe((n, group), 'a', 0, (n+1, group))
                source.observe((n, group), 'b', 0, (n-1, group))
        planner = AdaptivePlanner(source, window=1)
        planner.observe((1, 'x'), 'a', 0, (0, 'x'))
        self.assertEqual(planner.selected, 'global')
        planner.observe((1, 'y'), 'a', 0, (2, 'y'))
        planner.observe((2, 'x'), 'a', 0, (1, 'x'))
        self.assertEqual(planner.selected, 'scoped')
        planner.observe((1, 'y'), 'a', 0, (0, 'y'))
        planner.observe((1, 'z'), 'a', 0, (0, 'z'))
        self.assertEqual(planner.selected, 'global')
        self.assertEqual(source.edges[(1, 'x'), 'a'], (2, 'x'))

    def test_timeout_and_frozen_choice_leave_maps_and_scores_intact(self):
        import pickle
        from pattern_lab.transition_policy import AdaptivePlanner
        planner = AdaptivePlanner(TransitionPolicy(('a', 'b'), 5))
        before = pickle.dumps(planner)
        planner.choose((1,), False)
        planner.observe((1,), 'a', -1, None)
        self.assertEqual(before, pickle.dumps(planner))
