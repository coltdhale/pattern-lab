import unittest
from pattern_lab.policy import ActionValues


class FactorizedPolicyTests(unittest.TestCase):
    def test_update_generalizes_and_checkpoint_preserves_weights(self):
        model = ActionValues(('a', 'b'), representation='factorized', exploration=0)
        for _ in range(15):
            model.update(('room:one', 'cue:x', 'status:open'), 'a', 1)
        values = model.values(('room:two', 'cue:x', 'status:open'))
        self.assertGreater(values['a'], values['b'])
        self.assertEqual(ActionValues.restore(model.snapshot()).values(('room:two', 'cue:x', 'status:open')), values)
