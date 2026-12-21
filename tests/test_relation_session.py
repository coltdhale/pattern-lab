import sqlite3
import tempfile
import unittest
from pathlib import Path

from pattern_lab.relation_session import RelationSession
from pattern_lab.relations import Value


def n(v):
    return Value('scalar', 'items', '', v)


class SessionTests(unittest.TestCase):
    def test_confirmation_restart_and_duplicate_feedback(self):
        with tempfile.TemporaryDirectory() as d:
            path = str(Path(d) / 'state.db')
            db = sqlite3.connect(path)
            s = RelationSession(db, 'one', minimum=3, confirmation=4)
            s.issue('stale', n(2), n(3))
            for i in range(4):
                s.issue('train'+str(i), n(i), n(2))
                s.resolve('train'+str(i), n(i+2))
            self.assertEqual(s.status()['phase'], 'confirm')
            s.resolve('stale', n(5))
            self.assertEqual(s.status()['confirm_count'], 0)
            s.issue('before-restart', n(10), n(3))
            db.close()
            db = sqlite3.connect(path)
            s = RelationSession(db, 'one', minimum=3, confirmation=4)
            self.assertEqual(s.issue('before-restart', n(10), n(3)).kind, 'unknown')
            s.resolve('before-restart', n(13))
            before = s.status()
            self.assertFalse(s.resolve('before-restart', n(13)))
            self.assertEqual(s.status(), before)
            with self.assertRaises(ValueError):
                s.resolve('before-restart', n(14))
            for i in range(3):
                s.issue('confirm'+str(i), n(i+20), n(4))
                s.resolve('confirm'+str(i), n(i+24))
            self.assertEqual(s.status()['selected'], 'add')
            self.assertEqual(s.issue('new', n(55), n(-2)).data, 53)
            db.close()

    def test_failed_confirmation_never_promotes(self):
        db = sqlite3.connect(':memory:')
        s = RelationSession(db, 'x', minimum=3, confirmation=4)
        for i in range(4):
            s.issue(str(i), n(i), n(2))
            s.resolve(str(i), n(i+2))
        self.assertEqual(s.status()['phase'], 'confirm')
        for i in range(4):
            s.issue('c'+str(i), n(i+10), n(2))
            s.resolve('c'+str(i), n(i+8))
        self.assertEqual(s.status()['phase'], 'nominate')
        self.assertIsNone(s.status()['selected'])
        db.close()


class GraphStoreTests(unittest.TestCase):
    def test_snapshot_restart_and_stale_write(self):
        from pattern_lab.relation_graph import Definition, RelationGraph
        from pattern_lab.relation_store import GraphStore
        with tempfile.TemporaryDirectory() as d:
            path = str(Path(d) / 'graph.db')
            db = sqlite3.connect(path)
            store = GraphStore(db)
            graph = RelationGraph()
            graph.add(Definition('sum', 'add', (('input', 'a'), ('input', 'b'))))
            graph.issue('pending', 'sum', {'a': n(2), 'b': n(3)})
            graph.issue('done', 'sum', {'a': n(7), 'b': n(3)})
            graph.resolve('done', n(10))
            self.assertEqual(store.save('x', graph, 0), 1)
            db.close()
            db = sqlite3.connect(path)
            store = GraphStore(db)
            revision, restored = store.load('x')
            self.assertEqual(restored.issue('pending', 'sum', {'a': n(2), 'b': n(3)}).data, 5)
            self.assertTrue(restored.resolve('pending', n(5)))
            self.assertTrue(restored.resolve('done', n(10)))
            self.assertEqual(store.save('x', restored, revision), 2)
            with self.assertRaises(ValueError):
                store.save('x', graph, revision)
            self.assertIn('pending', store.load('x')[1].resolved)
            db.close()
