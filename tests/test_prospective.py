"""Forecasts can learn only from actual choices and their later outcomes."""
import json
import sqlite3
import unittest

from pattern_lab.prospective import Prospective


class Continuations(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.model = Prospective(self.db)
        self.step = 0

    def observe(self, site='a', action='inspect', menu=('inspect', 'wait'),
                reward=0., terminal=False, scope='free'):
        self.step += 1
        self.model.prepare(scope, site, {a: ({}, []) for a in menu}, True)
        view = self.model.commit(self.step, action)
        self.model.observe(self.step, [action], reward, terminal)
        return view

    def event(self, decision):
        return json.loads(self.db.execute(
            'SELECT effect FROM prospective_steps WHERE decision=?', (decision,)).fetchone()[0])

    def test_return_preserves_access_and_real_feedback_only(self):
        self.observe(reward=-1.)
        for _ in range(4):
            self.observe('b', 'wait', ('wait','trade'), 1.)
        self.assertNotIn('value', self.event(1))
        self.db.commit()
        self.model = Prospective(self.db)
        for _ in range(4):
            self.observe('a', 'wait', reward=1.)
        event = self.event(1)
        self.assertEqual((event['mode'], event['opened'], event['lost']), ('return', 1, 0))
        self.assertAlmostEqual(event['value'], 1.)
        self.model.observe(self.step, ['anything'], -1., True)
        self.assertEqual(self.observe()['support'], 1)
        self.assertEqual(self.model.views['wait']['support'], 0)

    def test_distinguishes_staying_from_departure(self):
        self.observe()
        for _ in range(self.model.horizon+1):
            self.observe('b', 'wait', ('wait',))
        self.assertEqual(self.event(1)['mode'], 'away')
        self.assertEqual(self.event(1)['lost'], 1)
        self.assertEqual(self.event(2)['mode'], 'stay')

    def test_never_joins_across_task_or_terminal(self):
        self.observe()
        self.observe(scope='other')
        self.observe(terminal=True)
        for _ in range(self.model.horizon):
            self.observe()
        for step in (1, 2, 3):
            self.assertNotIn('value', self.event(step))
        self.model.reset()
        self.assertEqual(self.observe()['support'], 0)

    def test_short_task_can_teach_and_one_terminal_counts_only_once(self):
        for _ in range(2):
            self.observe()
            self.observe(reward=-1., terminal=True)
        self.assertEqual(self.event(1)['value'], -1.)
        self.assertNotIn('value', self.event(2))
        self.assertEqual(self.observe()['support'], 2)
        self.observe(reward=.25)
        self.observe(reward=1., terminal=True)
        self.assertEqual(self.event(5)['steps'], 2)
        self.assertAlmostEqual(self.event(5)['value'], (.25+.9)/1.9)
        self.assertEqual(self.event(6)['value'], 1.)
        self.assertNotIn('value', self.event(7))
        self.assertEqual(self.db.execute('SELECT trials FROM prospective_quality').fetchone(), (1,))
        self.observe(reward=-1., terminal=True)
        self.assertNotIn('value', self.event(7))
        self.assertEqual(self.db.execute('SELECT trials FROM prospective_quality').fetchone(), (1,))

    def test_no_adjustment_in_shadow_or_after_recent_regression(self):
        self.db.execute("INSERT INTO prospective_quality VALUES ('free', 10, 1., .1)")
        for active, recent, expected in [(False,.1,0.), (True,-.1,0.), (True,.1,.05)]:
            self.db.execute('UPDATE prospective_quality SET recent=?', (recent,))
            self.model.prepare('free', 'a', {'x': ({}, [])}, active)
            self.model.views['x'].update(estimate=.5, gap=.2)
            scores = {'x': dict(score=0.)}
            self.model.adjust(scores)
            self.assertAlmostEqual(scores['x']['score'], expected)
