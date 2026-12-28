"""Cold starts, directed exploration and local generalization from resident feedback."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

from pattern_lab.episodic import EpisodicMemory
from pattern_lab.prerequisites import Prerequisites

if sys.platform == 'linux':
    from pattern_lab import resident


@unittest.skipUnless(sys.platform == 'linux', 'Linux supervisor')
class EmptyResident(unittest.TestCase):
    def test_no_seed_no_history_and_no_overwrite(self):
        for variant in ['relational', 'delayed-relational']:
            with self.subTest(variant=variant), tempfile.TemporaryDirectory() as root, \
                    patch.object(resident, 'HOME', Path(root)):
                resident.blank(variant)
                state, db = resident.restore()
                self.assertEqual(state['events'], 0)
                self.assertFalse(state['scores'])
                self.assertFalse(state['recent'])
                self.assertEqual(state['playground']['steps'], 0)
                self.assertEqual('farm' in state['playground'], variant == 'delayed-relational')
                self.assertEqual(state['discovery']['first'], {})
                with closing(resident.Worker(db, variant, discover=True)) as worker:
                    self.assertEqual(worker.call('graph')['total'], 0)
                    self.assertEqual(worker.initial['decisions'], 0)
                    self.assertEqual(worker.initial['associations'], 0)
                    self.assertEqual(worker.initial['transitions'], 0)
                with self.assertRaises(FileExistsError):
                    resident.blank(variant)
                self.assertEqual(resident.restore(), (state,db))

    def test_lockdown_is_never_cleared_by_blank(self):
        with tempfile.TemporaryDirectory() as root, patch.object(resident, 'HOME', Path(root)):
            latch = Path(root)/'lockdown'
            latch.touch()
            with self.assertRaises(FileExistsError):
                resident.blank('relational')
            self.assertTrue(latch.exists())


class Discovery(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.db.execute('CREATE TABLE live_decisions(id INTEGER PRIMARY KEY,stream,scope,action,success,terminal)')
        self.memory = EpisodicMemory(self.db)
        self.planner = Prerequisites(self.db, discover=True)
        self.start = dict(stream='s', sensors=[0,0], actions=['go'], symbols=['x/r'])

    def test_curiosity_uses_only_observed_directed_paths_and_decays(self):
        other = dict(self.start, sensors=[1,0], actions=['back','inspect'])
        for i, item in enumerate([self.start, other, self.start], 1):
            self.memory.record(i, item, i)
        self.memory.link(1, 'go', 2)
        self.memory.link(2, 'back', 3)
        tip = self.planner.opportunity(self.start)
        self.assertEqual((tip['first'],tip['option'],tip['hops']), ('go','inspect',1))
        self.assertGreater(tip['bonus'], 0)
        self.assertIsNone(self.planner.opportunity(dict(self.start, actions=['other'])))
        self.assertIsNone(self.planner.opportunity(dict(self.start, goal='g')))
        self.assertIsNone(self.planner.opportunity(dict(self.start, stream='other')))
        self.assertIsNone(self.planner.opportunity(self.start, budget=1))
        self.assertIsNone(Prerequisites(self.db).opportunity(self.start))
        self.assertEqual(Prerequisites(self.db, discover=True).opportunity(self.start), tip)
        self.memory.record(4, other, 4)
        self.memory.record(5, other, 5)
        self.memory.link(4, 'inspect', 5)
        self.assertIsNone(self.planner.opportunity(self.start))

    def ending(self, i, value, success, context='z'):
        item = dict(self.start, symbols=['x/r','y/'+value,'c/'+context])
        self.memory.record(i, item, i)
        self.db.execute('INSERT INTO live_decisions VALUES (?,?,?,?,?,1)',
                        (i,'s',json.dumps(['g','actions']),'finish',success))

    def test_one_binding_needs_a_matched_failure_and_cannot_extrapolate(self):
        ready = dict(self.start, goal='g', symbols=['x/r','y/r','c/z'], actions=['finish'])
        self.ending(1,'r',True)
        self.ending(2,'k',False,'changed')
        self.assertIsNone(self.planner.predict(ready, 3))
        self.ending(3,'k',False)
        plan = self.planner.predict(ready, 4)
        self.assertEqual((plan['stage'],plan['contrast'],plan['support']),('bound',[3],1))
        self.assertIsNone(Prerequisites(self.db).predict(ready, 4))
        self.assertIsNone(self.planner.predict(dict(ready, symbols=['x/t','y/t','c/z']), 4))
        self.assertIsNone(self.planner.contrast(('x','y'), dict(x='r',y='r'),
                                                [(3,dict(x='r',y='k'))], dict(x='t',y='r')))
        self.ending(4,'r',False)
        self.assertIsNone(self.planner.predict(ready, 5))
