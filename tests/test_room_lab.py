from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pattern_lab.room_lab import RoomLab


class RoomLabTests(unittest.TestCase):
    def test_persist_batches_and_frozen_trace(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'patterns.sqlite3'
            lab = RoomLab(path)
            self.assertEqual(lab.status('choice')['training_episodes'], 0)
            trained = lab.run('choice', 8)
            self.assertEqual(trained['training_episodes'], 8)
            self.assertGreater(trained['action_model_count'], 0)
            last = trained['last_run']['last_episode']
            self.assertIn('observations', last['trace'][0])
            self.assertIn('reward', last['trace'][-1])
            restored = RoomLab(path)
            self.assertEqual(restored.status('choice')['training_episodes'], 8)
            evaluated = restored.run('choice', 4, learn=False, reverse_controls=True)
            self.assertEqual(evaluated['training_episodes'], 8)
            self.assertEqual(evaluated['action_models'], trained['action_models'])
            self.assertEqual(evaluated['last_run']['episodes'], 4)
            self.assertEqual(restored.status('movement')['training_episodes'], 0)
            with self.assertRaises(ValueError):
                restored.run('choice', 21)
            with self.assertRaises(ValueError):
                restored.run('../unlisted', 1)

    def test_partial_batch_commits_completed_episodes(self):
        with TemporaryDirectory() as directory:
            lab = RoomLab(Path(directory) / 'patterns.sqlite3')
            checks = iter((True, True, False))
            result = lab.run('choice', 10, continue_running=lambda: next(checks))
            self.assertEqual(result['last_run']['episodes'], 2)
            self.assertTrue(result['last_run']['interrupted'])
            self.assertEqual(result['training_episodes'], 2)
            self.assertEqual(lab.status('choice')['training_episodes'], 2)
            self.assertIsNotNone(result['last_run']['last_episode'])
