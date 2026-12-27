import json
import sqlite3
import unittest

from pattern_lab.episodic import EpisodicMemory
from pattern_lab.prerequisites import Prerequisites, apply_forecast, fields


class LearnedPrerequisites(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.db.execute('CREATE TABLE live_decisions(id INTEGER PRIMARY KEY,stream,scope,action,success,terminal)')
        self.memory = EpisodicMemory(self.db)
        self.planner = Prerequisites(self.db)
        self.item = dict(stream='s', goal='g', symbols=['slot/_','ask/r','seen/_'],
                         actions=['turn','go','rest'], sensors=[0,0])

    def add(self, i, symbols, x=0, actions=None):
        self.memory.record(i, dict(stream='s', symbols=symbols, sensors=[x,0], actions=actions), i)

    def terminal(self, ident, value, success):
        self.add(ident, ['ask/'+value, 'slot/'+value])
        self.db.execute('INSERT INTO live_decisions VALUES (?,?,?,?,?,1)',
                        (ident, 's', json.dumps(['g', 'actions']), 'finish', success))

    def teach(self):
        for i, value in [(1,'a'),(4,'b')]:
            self.add(i, ['seen/'+value, 'slot/_'])
            self.add(i+1, ['seen/_', 'slot/'+value])
            self.memory.link(i, 'collect', i+1)
            self.terminal(i+2, value, True)
        self.add(7, ['slot/_'], actions=['turn'])
        self.add(8, ['slot/_'], actions=['go'])
        self.add(9, ['slot/_','seen/r'], 1)
        self.memory.link(7, 'turn', 8)
        self.memory.link(8, 'go', 9)

    def test_chain_uses_only_prior_observations_and_generalizes_to_unseen_binding(self):
        self.teach()
        plan = self.planner.predict(self.item, 10)
        self.assertEqual(plan['actions'], ['go'])
        self.assertEqual((plan['evidence'], plan['terminal'], plan['age']), (9,6,1))
        locked = dict(self.item, actions=['turn','rest'])
        self.assertEqual(self.planner.predict(locked, 10)['actions'], ['turn','go'])
        self.assertIsNone(self.planner.predict(dict(self.item, actions=['rest']), 10))
        here = dict(self.item, symbols=['seen/r','ask/r','slot/_'], sensors=[1,0], actions=['collect'])
        self.assertEqual(self.planner.predict(here, 11)['actions'], ['collect'])
        ready = dict(self.item, symbols=['slot/r','ask/r'], actions=['finish'])
        self.assertEqual(self.planner.predict(ready, 12)['stage'], 'bound')
        self.assertIsNone(self.planner.predict(dict(ready, goal='different'), 12))
        self.assertIsNone(self.planner.predict(dict(ready, goal=None), 12))

    def test_own_feedback_is_required_and_does_not_double_count_on_restore(self):
        self.teach()
        self.db.execute('UPDATE live_decisions SET terminal=NULL,success=NULL WHERE id=6')
        self.assertIsNone(self.planner.predict(self.item, 10))
        self.db.execute('UPDATE live_decisions SET terminal=1,success=1 WHERE id=6')
        original = self.planner.predict(self.item, 11)
        self.assertEqual(original['support'], 2)
        self.db.execute('DELETE FROM live_decisions')
        self.db.commit()
        copy = sqlite3.connect(':memory:')
        self.addCleanup(copy.close)
        copy.deserialize(self.db.serialize())
        self.assertEqual(Prerequisites(copy).predict(self.item, 11), original)

    def test_contradiction_at_old_site_and_conflicting_feedback(self):
        self.teach()
        self.add(10, ['seen/different'], 0)
        self.assertIsNotNone(self.planner.predict(self.item, 11))
        self.add(11, ['seen/different'], 1)
        self.assertIsNone(self.planner.predict(self.item, 12))
        self.terminal(12, 'u', False)
        self.terminal(13, 'v', False)
        ready = dict(self.item, symbols=['slot/r','ask/r'], actions=['finish'])
        self.assertIsNone(self.planner.predict(ready, 14))
        self.assertNotIn('key', fields(['key/a','key/b']))

    def test_mask_leaves_original_forecast_untouched(self):
        self.teach()
        plan = self.planner.predict(self.item, 12)
        forecast = dict(go=dict(value=-.3,support=4), rest=dict(value=0,support=0))
        hidden = dict(plan, masked=True)
        apply_forecast(hidden, forecast)
        self.assertEqual(forecast['go'], dict(value=-.3,support=4))
        apply_forecast(plan, forecast)
        self.assertEqual(forecast['go']['value'], hidden['estimate'])
        self.assertEqual(forecast['rest'], dict(value=0,support=0))

    def test_context_reset_reopens_unconfirmed_evidence_without_erasing_history(self):
        self.teach()
        self.add(10, ['seen/_'], 1)
        self.assertIsNone(self.planner.predict(self.item, 11))
        start = dict(self.item, reset_context=True)
        self.assertEqual(self.planner.predict(start, 11)['evidence'], 9)
        self.memory.record(11, start, 11)
        self.assertEqual(self.planner.predict(self.item, 12)['evidence'], 9)
        self.add(12, ['seen/z'], 1)
        self.assertIsNone(self.planner.predict(self.item, 13))
