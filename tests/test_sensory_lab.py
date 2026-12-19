import sqlite3
import unittest

from pattern_lab.sensory_lab import SensoryLab


class SensoryLabTests(unittest.TestCase):
    def test_order_and_checkpoint(self):
        with sqlite3.connect(':memory:') as db:
            lab = SensoryLab(db)
            for _ in range(8):
                lab.observe(image='#.#', text='ab', sensors=[.2, .8])
            self.assertIn(('byte:97', 'byte:98'), lab.byte_rules)
            self.assertNotIn(('byte:98', 'byte:97'), lab.byte_rules)
            restored = SensoryLab(db)
            self.assertEqual(lab.status(), restored.status())
            self.assertEqual(lab.byte_rules, restored.byte_rules)
            self.assertEqual(lab.lab.patterns, restored.lab.patterns)
            result = restored.observe(text='ab')
            self.assertTrue(any(o['model_id'].startswith('chunk:') and o['region'] == [0, 2]
                                for o in result['occurrences']))
            reversed_result = restored.observe(text='ba')
            self.assertFalse(any(o['model_id'].startswith('chunk:') for o in reversed_result['occurrences']))

    def test_repeated_positions(self):
        with sqlite3.connect(':memory:') as db:
            result = SensoryLab(db).observe(text='aa')
            self.assertEqual(result['occurrences'][0]['model_id'], result['occurrences'][1]['model_id'])
            self.assertEqual([o['region'] for o in result['occurrences']], [[0], [1]])
