import unittest

from examples.context_conflict import run


class ContextConflictTests(unittest.TestCase):
    def test_local_reversal_exposes_global_sharing_tradeoff(self):
        self.assertEqual(run(True), {'room1': 6, 'room2': 0})
        self.assertEqual(run(False), {'room1': 1, 'room2': 6})

    def test_scoped_reversal_preserves_other_context(self):
        self.assertEqual(run(True, scoped=True), {'room1': 6, 'room2': 6})

    def test_evidence_can_cross_irrelevant_field_but_exclude_other_room(self):
        from pattern_lab.transition_policy import TransitionPolicy
        policy = TransitionPolicy(('x', 'y'), 1, scoped=True)
        for room in ('a', 'b'):
            for light in (0, 1):
                for sound in (0, 1):
                    state = (room, 2, light, sound)
                    for action, pos in [('x', 3), ('y', 1)]:
                        policy.observe(state, action, 0, (room, pos, light, sound))
        policy.observe(('a', 2, 0, 0), 'x', 0, ('a', 1, 0, 0))
        self.assertEqual(policy.edges[('a', 2, 1, 0), 'x'][1], 3)
        policy.observe(('a', 2, 1, 1), 'y', 0, ('a', 3, 1, 1))
        self.assertEqual(policy.edges[('a', 2, 1, 0), 'x'][1], 1)
        self.assertEqual(policy.edges[('b', 2, 1, 0), 'x'][1], 3)
