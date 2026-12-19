import sqlite3
import unittest

from pattern_lab.development import DevelopmentLab


class DevelopmentMemoryTests(unittest.TestCase):
    def test_snapshot_roundtrip_and_read_only_evaluation(self):
        lab = DevelopmentLab()
        for _ in range(20):
            for value in (0., 1.):
                lab.observe({'vision': [value], 'text': [value]})
        with sqlite3.connect(':memory:') as db:
            lab.save(db)
            restored = DevelopmentLab.load(db)
            self.assertEqual(lab.patterns, restored.patterns)
            self.assertEqual(lab.joints, restored.joints)
            self.assertEqual(lab.candidates, restored.candidates)
            self.assertEqual(lab.steps, restored.steps)
            self.assertEqual(lab.banks, restored.banks)
            self.assertEqual(lab.associations('vision:0', 'text'), restored.associations('vision:0', 'text'))
            before = db.execute('SELECT state FROM development_snapshot').fetchone()[0]
            restored.observe({'vision': [.01], 'text': [.01]}, learn=False)
            restored.save(db)
            self.assertEqual(before, db.execute('SELECT state FROM development_snapshot').fetchone()[0])

    def test_empty_database(self):
        with sqlite3.connect(':memory:') as db:
            self.assertEqual(DevelopmentLab.load(db).steps, 0)


if __name__ == '__main__':
    unittest.main()
