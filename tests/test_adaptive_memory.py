import unittest

from pattern_lab.model_reuse import AdaptiveMemory


class MemoryTests(unittest.TestCase):
    def test_noise_change_and_recall(self):
        learner = AdaptiveMemory(2)
        for i in range(64):
            learner.observe((i % 2, i // 2 % 2), i % 2)
        self.assertTrue(learner.trusted)
        learner.observe((0, 0), 1)
        for _ in range(5):
            learner.observe((0, 0), 0)
        self.assertEqual(learner.changes, 0)
        for i in range(64):
            learner.observe((i % 2, i // 2 % 2), 1 - i % 2)
        self.assertEqual(learner.predict((0, 1)), 1)
        for i in range(5):
            learner.observe((i % 2, i // 2 % 2), i % 2)
        self.assertEqual(learner.recalls, 1)
        self.assertEqual(learner.predict((0, 1)), 0)
        self.assertEqual(learner.predict((1, 1)), 1)

    def test_outdated_map_cannot_override_conflicting_feedback(self):
        learner = AdaptiveMemory(1, archive_limit=1)
        for label in (1, 2, 3):
            for i in range(40):
                learner.observe((i % 2,), label)
            self.assertEqual(learner.predict((0,)), label)
        self.assertEqual(len(learner.archive), 1)
        self.assertEqual(learner.recalls, 0)

    def test_rare_consistent_revision_does_not_reset_other_keys(self):
        learner = AdaptiveMemory(1)
        for i in range(64):
            learner.observe((i % 2,), i % 2)
        for _ in range(3):
            learner.observe((1,), 7)
            for _ in range(10):
                learner.observe((0,), 0)
        self.assertEqual(learner.predict((1,)), 7)
        self.assertEqual(learner.predict((0,)), 0)
        self.assertEqual(learner.changes, 0)


class CalibrationTests(unittest.TestCase):
    def test_temporary_disagreement_increases_required_evidence(self):
        from pattern_lab.model_reuse import CalibratedMemory
        learner = CalibratedMemory(1)
        for _ in range(30):
            learner.observe((0,), 0)
        for _ in range(4):
            learner.observe((0,), 1)
        self.assertEqual(learner.evidence_needed(), 3)
        for _ in range(30):
            learner.observe((0,), 0)
        self.assertEqual(learner.evidence_needed(), 5)
        changes = learner.changes
        for _ in range(4):
            learner.observe((0,), 1)
        self.assertEqual(learner.changes, changes)
        learner.observe((0,), 1)
        self.assertEqual(learner.changes, changes + 1)

    def test_persistent_change_does_not_raise_threshold(self):
        from pattern_lab.model_reuse import CalibratedMemory
        learner = CalibratedMemory(1)
        for label in (0, 1):
            for _ in range(40):
                learner.observe((0,), label)
        self.assertEqual(learner.evidence_needed(), 3)
        self.assertEqual(learner.predict((0,)), 1)
