import copy
import sqlite3
import unittest

from pattern_lab.delayed_recall import DelayedRecall
from pattern_lab.development_metrics import record_senses
from pattern_lab.resident import check_decision, check_readings
from pattern_lab.resident_worker import Student


class Forecasts(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.recall = DelayedRecall(self.db)
        self.recall.senses = self.recall.mode = 'active'
        self.tick = 0

    def step(self, values, **extra):
        self.tick += 1
        frame = dict(stream='playground', tick=self.tick, id=self.tick,
                     timing={'active':float(self.tick)}, actions=['tap'], sensors=values, **extra)
        self.recall.observe(frame)
        self.recall.issue(frame,'tap')
        return self.recall.preview

    def test_inertia_beats_an_action_that_only_coincides_with_change(self):
        for i in range(40):
            view = self.step([i/100])
        for (method, estimate), lag in zip((row[0] for row in view[:3]), (1,4,16)):
            self.assertIn(method, ('1','4','16'))
            self.assertAlmostEqual(estimate, .39 + lag/100)
        self.assertEqual(self.db.execute(
            "SELECT trials FROM reading_methods WHERE lag=1 AND method='1'").fetchone(), (38,))
        self.assertEqual(self.recall.last['confirmed'], 0)

    def test_adding_channels_keeps_committed_forecasts_and_stable_old_keys(self):
        self.recall.senses = 'off'
        for _ in range(6):
            self.step([.5, .8, .1, .0])
        prior = self.recall.history['playground'][-1]
        self.recall.save()
        self.recall = DelayedRecall(self.db)
        self.recall.mode = self.recall.senses = 'active'
        current = self.step([.5, .8, .1, .0, .5, .2])
        self.assertEqual(self.recall.last['available'], 6)
        self.assertEqual(prior['keys'], self.recall.history['playground'][-1]['keys'][:4])
        self.assertEqual(current[0][-1], ['still',.2])
        self.assertEqual(self.db.execute('SELECT count FROM delayed_quality WHERE lag=1').fetchone(), (24,))
        self.step([.5, .8, .1, .0, .4, .4])
        self.assertEqual(self.db.execute('SELECT count FROM delayed_quality WHERE lag=1').fetchone(), (30,))

    def test_no_learning_across_discontinuity_or_missing_result(self):
        for i in range(7):
            self.step([i/10])
        before = self.db.execute('SELECT sum(trials) FROM reading_methods').fetchone()
        self.step([.5], reset_context=True)
        self.assertEqual(self.recall.last['available'], 0)
        self.assertEqual(self.db.execute('SELECT sum(trials) FROM reading_methods').fetchone(), before)
        self.assertFalse(self.db.execute('SELECT 1 FROM reading_methods WHERE lag>=16').fetchone())

    def test_real_forecast_checked_on_next_reading_never_on_its_own_frame(self):
        metrics, world = {}, {}
        for i, x in enumerate((.4, .6)):
            rows = self.step([x])
            record_senses(metrics, world, dict(id=i+1, reading_forecasts=rows), dict(sensors=[x]))
        score = metrics['senses']['channels']['0']
        self.assertEqual(score['count'], 1)
        self.assertAlmostEqual(score['error'], .04)
        self.assertEqual(score['error'], score['persistence'])
        record_senses(metrics, world, dict(id=3), dict(sensors=[.2]))
        self.assertNotIn('reading_forecasts', world)

    def test_learner_cannot_supply_bad_readings_or_claim_the_opposite_condition(self):
        view = self.step([.4])
        example = dict(study={}, reading_forecasts=view, route={'sensation':dict(
            channel=0,cutoff=.5,high=True,matched=False,advancing=False,operation='tap',
            trials=50,checked=10,gain=.2,chance=.3,alternative=None)})
        check_readings(example, ['tap'], [.4])
        with self.assertRaises(ValueError):
            check_readings(example, ['tap'], [.8])
        for pair in (['action', 2.], ['still', float('nan')], ['unknown', .5]):
            forged = copy.deepcopy(example)
            forged['reading_forecasts'][0][0] = pair
            with self.assertRaises(ValueError):
                check_readings(forged, ['tap'], [.4])

    def test_grade_all_horizons_across_restart_and_expire_at_reset(self):
        metrics, world = {}, {}
        for tick in range(65):
            if tick == 32:
                metrics = copy.deepcopy(metrics)
            forecasts = [[['still', float(tick == 0)]] for _ in range(4)]
            record_senses(metrics, world, dict(number=tick+1, id=tick+1, reading_forecasts=forecasts),
                          dict(sensors=[0.]))
        longer = metrics['senses']['longer']
        self.assertEqual(len(metrics['pending_readings']), 64)
        for lag in (4,16,64):
            score = longer[str(lag)]['0']
            self.assertEqual(score['count'], 65-lag)
            self.assertEqual(score['error'], 1.)
        record_senses(metrics, world, dict(id=66, reading_forecasts=forecasts),
                      dict(sensors=[1.], reset_context=True))
        self.assertEqual(len(metrics['pending_readings']), 1)
        self.assertEqual(longer['64']['0']['count'], 1)


class RealChoices(unittest.IsolatedAsyncioTestCase):
    async def test_sensing_is_not_a_reward_or_a_goal(self):
        for mode in ('active','shadow','off'):
            db = sqlite3.connect(':memory:')
            self.addCleanup(db.close)
            student = Student(db, 'relational', discover=True, mixture='active')
            student.explorer.delayed.mode = 'active'
            student.explorer.senses = mode
            await student.engine.start()
            try:
                for i in range(6):
                    inputs = dict(stream='playground', symbols=['neutral'], actions=['watch'],
                                  sensors=[.1,.2,0.,i/10,.3,.5])
                    decision = await student.decide(inputs, [i,i])
                    self.assertEqual(check_decision(decision, ['watch'], inputs['sensors']), 'watch')
                    self.assertEqual('reading_forecasts' in decision, mode!='off')
                    self.assertNotIn('intention', decision)
                    outcome = await student.experience(None)
                    self.assertEqual(outcome['reward'], -.1)
            finally:
                await student.engine.stop()
