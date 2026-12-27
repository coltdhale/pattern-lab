"""Upgrade checks using synthetic events, with no live volume access."""
from hashlib import sha256
import io
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

if sys.platform == 'linux':
    from pattern_lab import promotion, resident
    from pattern_lab.isolation import encoded, send
    from pattern_lab.resident_worker import Student


@unittest.skipUnless(sys.platform == 'linux', 'Linux supervisor')
class Promotion(unittest.TestCase):
    def setUp(self):
        self.state = dict(events=3, playground=dict(steps=3), scores=dict(Delivery=dict(wins=1, trials=1)))
        self.events = [
            dict(topic='Playground', number=i, id=10*i, observation=dict(
                 stream='playground', actions=['move'], symbols=['a/b'], sensors=[0, 0], goal='example'),
                 action='move', timing=dict(active=i), goal='example', success=None, reward=-.01,
                 detail='private', effect=['hidden'])
            for i in range(1, 4)]
        self.events[1].update(success=True, reward=1.)
        self.events.insert(2, dict(topic='Start'))
        self.calls = []

    initial = dict(newest=30)

    def call(self, op, **params):
        self.assertEqual(op, 'index')
        self.calls.append(params)
        return True

    def replay(self):
        return promotion.reindex(self.state, self, map(json.dumps, self.events))

    def test_projection_breaks_links_at_restart_and_skips_pending_feedback(self):
        summary = self.replay()
        self.assertEqual(summary['endings'], 1)
        self.assertEqual(self.calls[1]['ending'], ('example','move',True))
        self.assertEqual(self.calls[1]['previous'], (10,'move'))
        self.assertNotIn('previous', self.calls[2])
        self.assertNotIn('ending', self.calls[2])
        self.assertNotIn('private', str(self.calls))
        self.assertNotIn('hidden', str(self.calls))

    def test_history_must_be_complete_and_consistent(self):
        self.events[1]['reward'] = -1.
        with self.assertRaises(ValueError):
            self.replay()
        self.events.pop(1)
        with self.assertRaises(ValueError):
            self.replay()

    def test_index_does_not_recredit_or_duplicate_existing_receipts(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.execute('CREATE TABLE live_decisions(id, stream, scope, action, success)')
        db.execute('INSERT INTO live_decisions VALUES (20,?,?,?,1)',
                   ('playground',json.dumps(['example','actions']),'move'))
        db.execute('INSERT INTO live_decisions(id) VALUES (30)')
        before = db.execute('SELECT * FROM live_decisions').fetchall()
        self.replay()
        source = io.BytesIO()
        for record in self.calls:
            send(source, encoded(dict(record, op='index')))
        send(source, encoded(dict(op='save')))
        source.seek(0)
        promotion.index_memory(db, source, io.BytesIO())
        self.assertEqual(db.execute('SELECT * FROM live_decisions').fetchall(), before)
        self.assertEqual(db.execute('SELECT id,success FROM episode_endings').fetchall(), [(20,1)])
        self.assertEqual(db.execute('SELECT source,target FROM episode_transitions').fetchall(), [(10,20)])

    def test_farm_keeps_delayed_controller_and_checks_action_menu(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        name = promotion.target(dict(variant='delayed'))
        student = Student(db, name)
        self.assertIsNotNone(student.prerequisites)
        self.assertIn('delayed', student.direction.summary())
        msg = dict.fromkeys('count id memory resources rule score skill strategy timing'.split())
        msg.update(action='a', votes={'a':1}, active=[], reason='acted', anticipation={}, recall=[], route={})
        self.assertEqual(resident.check_decision(msg, ['a']), 'a')
        for invalid in (dict(msg, action='b'), dict(msg, extra=True), dict(msg, recall=[{}]*5)):
            with self.assertRaises(ValueError):
                resident.check_decision(invalid, ['a'])

    def test_install_guards_current_parent_lockdown_and_world_state(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(resident, 'HOME', Path(folder)):
            base = dict(self.state, version=1)
            resident.checkpoint(base, b'original')
            path = Path(folder)/'current.kev'
            original = path.read_bytes()
            parent = sha256(original).hexdigest()
            def install(state):
                buf = io.BytesIO()
                send(buf, encoded(dict(state, variant='relational', promotion=dict(parent=parent))))
                send(buf, b'SQLite format 3\0new')
                buf.seek(0)
                promotion.install(buf, parent, sha256(buf.getvalue()).hexdigest())
            latch = Path(folder)/'lockdown'
            latch.touch()
            with self.assertRaises(RuntimeError):
                install(base)
            latch.unlink()
            with self.assertRaises(ValueError):
                install(dict(base, events=4))
            self.assertEqual(path.read_bytes(), original)
            install(base)
            self.assertEqual((Path(folder)/'previous.kev').read_bytes(), original)
            with self.assertRaises(ValueError):
                install(base)
