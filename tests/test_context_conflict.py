import unittest

from examples.context_conflict import run


class ContextConflictTests(unittest.TestCase):
    def test_local_reversal_exposes_global_sharing_tradeoff(self):
        self.assertEqual(run(True), {'room1': 6, 'room2': 0})
        self.assertEqual(run(False), {'room1': 1, 'room2': 6})
