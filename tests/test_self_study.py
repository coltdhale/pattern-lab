"""Short, deterministic probes on disposable Kev learners."""
import random
import sqlite3
import unittest

from pattern_lab.advisory import evolve
from pattern_lab.resident import check_decision
from pattern_lab.resident_worker import Student
from pattern_lab.self_study import SelfStudy, alternatives, evaluate


class StudyTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.study = SelfStudy(self.db)
        self.tick = 0

    def step(self, position, action, value, goal=None, symbol='plain'):
        self.tick += 1
        item = dict(id=self.tick, tick=self.tick, stream='playground',
                    sensors=[position, 0.], symbols=[symbol], goal=goal,
                    actions=['inspect', 'go', 'wait'], timing=dict(active=self.tick))
        offers = self.study.prepare(item, (), 16)
        self.study.commit(item, action)
        report = self.study.report
        self.study.settle(self.tick, ['reading', value])
        return offers, report

    def question(self):
        for value in (0, 1, 1, 1):
            self.step(1., 'inspect', value)

    def test_generates_question_from_falling_error(self):
        self.question()
        offers, report = self.step(1., 'wait', 0)
        self.assertEqual(set(offers), {'inspect'})
        self.assertEqual(report['status'], 'deferred')
        self.assertEqual(report['origin'], 4)
        _, report = self.step(1., 'inspect', 1)
        self.assertEqual(report['status'], 'attempted')
        self.assertIsNone(self.study.focus)

    def test_evolution_and_counterfactuals(self):
        def move(target):
            return dict(terminal=float(target is None), outcomes={} if target is None else {target: .9})
        graph = {'a': {'go': move('b'), 'skip': move('d')},
                 'b': {'turn': move('c')}, 'c': {'inspect': move(None)}, 'd': {}}
        prediction, route = evolve(graph, 'a', 16, 7)['go']
        self.assertEqual(route, ('go', 'turn', 'inspect'))
        self.assertAlmostEqual(prediction, .81)
        variants = list(alternatives(route))
        self.assertIn(('turn','go','inspect'), variants)
        self.assertTrue(all(evaluate(graph, 'a', path) == 0 for path in variants[1:]))
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM study_log').fetchone()[0], 0)

    def test_multistep_goal_survives_interruption_and_restore(self):
        self.step(0., 'go', 0)
        self.step(.5, 'go', 0)
        self.question()
        _, report = self.step(0., 'go', 0)
        self.assertEqual(report['steps'], 3)
        origin = report['origin']
        offers, pause = self.step(.5, 'wait', 0, goal='other')
        self.assertFalse(offers)
        self.assertEqual(pause['status'], 'suspended')
        self.db.commit()
        restored = sqlite3.connect(':memory:')
        self.addCleanup(restored.close)
        self.db.backup(restored)
        self.study = SelfStudy(restored)
        _, resumed = self.step(.5, 'go', 0)
        self.assertEqual((resumed['origin'], resumed['steps']), (origin, 2))
        self.assertEqual(self.step(1., 'inspect', 1)[1]['status'], 'attempted')

    def test_forecaster_learns_visible_cue(self):
        rng = random.Random(37)
        bits = [rng.randrange(2) for _ in range(64)]
        reports = [self.step(0., 'inspect', bit, symbol=str(bit))[1] for bit in bits]
        self.assertEqual(reports[0]['method'], 'none')
        self.assertIn('visible', {r['method'] for r in reports})
        self.assertGreater(reports[-1]['advantage'], 0)
        correct = sum((r['numeric'][0][1] > .5) == bit for r,bit in zip(reports[-32:],bits[-32:]))
        self.assertGreaterEqual(correct, 28)


class KevLoop(unittest.IsolatedAsyncioTestCase):
    async def test_delayed_credit_with_real_decisions(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        kev = Student(db, 'relational', discover=True, mixture='active')
        kev.explorer.delayed.mode = 'active'
        await kev.engine.start()
        self.addAsyncCleanup(kev.engine.stop)
        reports = []
        for i in range(72):
            bit = (i//3)%2
            control, value = [('mark', bit), ('pause', 0), ('inspect', bit)][i%3]
            inputs = dict(stream='playground', sensors=[0., 0., 1.],
                          symbols=['same'], actions=[control])
            decision = await kev.decide(inputs, [float(i), float(i)])
            self.assertEqual(check_decision(decision, inputs['actions']), control)
            if control == 'inspect':
                reports.append(decision['study'])
            feedback = await kev.experience(['reading', value])
        self.assertEqual([r['steps'] for r in feedback['delayed']['horizons']], [1,4,16,64])
        self.assertEqual(reports[-1]['method'], '4')
        mass, gain = db.execute("SELECT sum(mass),sum(gain) FROM study_credit WHERE action='inspect'").fetchone()
        self.assertGreater(gain, 0.)
        self.assertLessEqual(mass, len(reports))
