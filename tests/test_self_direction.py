"""Exercise the experimental mechanisms using unrelated symbols and actions."""
import json
import math
import sqlite3
import unittest

from pattern_lab.resident_worker import Student
from pattern_lab.self_direction import (
    ContextBank, Direction, FormulaBank, SIGNALS, complexity, evaluate, relations, weight,
)


class DirectionTests(unittest.TestCase):
    def test_shared_roles_transfer_without_identifiers(self):
        def signatures(x,y):
            return [f.name for f in relations(['u/'+x,'v/'+y,'no_field'])]
        self.assertEqual(signatures('one','one'), signatures('blue','blue'))
        self.assertNotEqual(signatures('one','one'), signatures('one','two'))
        self.assertEqual(list(relations([])), [])

    def test_clues_learn_forward_only_and_retain_their_memory(self):
        bank = ContextBank({})
        results = []
        for value in [1,0,0,1,1,0,1,0,0,0,1,1]*4:
            bank.prepare(dict(symbols=[f'sign/{value}'],sensors=[0]), ['a'])
            outcome = ['event',value]
            baseline = dict(correct=None if not results else False)
            results.append(bank.learn('a',outcome,baseline))
            bank = ContextBank(json.loads(json.dumps(bank.data)))
        self.assertIsNone(results[0]['correct'])
        self.assertFalse(results[1]['correct'])
        self.assertEqual(results[-1]['clue'],'field/sign')
        self.assertTrue(all(r['correct'] for r in results[-12:]))

    def test_invalid_arithmetic_abstains_and_never_executes_text(self):
        self.assertIsNone(evaluate(('divide',0,1), [1.,0.]))
        self.assertIsNone(evaluate(('add',('divide',0,1),1),[1.,0.]))
        self.assertIsNone(evaluate(('multiply',0,0),[1e9]))
        with self.assertRaises(ValueError):
            evaluate(('unknown',0,1),[3.,4.])

    def test_composition_retirement_and_cost_bounds(self):
        bank = FormulaBank({})
        maximum = 0
        for i in range(128):
            bank.evolve(dict(retention=8,arithmetic=5))
            features = {k:math.sin(i+j) for j,k in enumerate(SIGNALS)}
            score,receipt = bank.predict(features)
            self.assertTrue(math.isfinite(score))
            bank.settle(receipt,-features['utility'])
            maximum = max(maximum,max(complexity(u['tree']) for u in bank.units.values()))
            self.assertLessEqual(len(bank.units),len(SIGNALS)+8)
        self.assertGreater(weight(bank.units['1']),0)
        self.assertGreater(maximum,1)
        self.assertLessEqual(maximum,5)
        self.assertGreater(bank.count['retired'],0)

    def test_direction_can_reverse_an_action_ranking(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.execute('CREATE TABLE play_effects (effect TEXT, encounters INTEGER)')
        policy = Direction(db,True)
        for i in range(48):
            policy.prepare(dict(id=i),['u','v'],{})
            scores = {k:dict(dict.fromkeys(SIGNALS,0.), utility=sign,score=.1*sign)
                      for k,sign in [('u',1.),('v',-1.)]}
            policy.adjust(scores, 'scope', dict(arithmetic=8,retention=8))
            action = 'u' if i%2 else 'v'
            policy.feedback(action, None, dict(correct=None), -scores[action]['utility'],False,None,.95)
        self.assertGreater(scores['v']['score'],scores['u']['score'])
        self.assertGreater(policy.summary()['scopes']['scope']['reranked'],0)


class OnlineTests(unittest.IsolatedAsyncioTestCase):
    async def start(self, variant, image=None):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        if image:
            db.deserialize(image)
        learner = Student(db,variant)
        await learner.engine.start()
        self.addAsyncCleanup(learner.engine.stop)
        return learner

    async def test_real_terminal_feedback_survives_snapshot(self):
        item = dict(stream='playground',sensors=[.5],symbols=['p/7','q/7'],goal='unknown',actions=['go'])
        first = await self.start('adaptive')
        decision = await first.decide(item,[1,100])
        self.assertIn('relation/equal/p/q',decision['active'])
        await first.experience(['sample',1],task=True)
        before = first.direction.summary()
        self.assertEqual(next(iter(before['scopes'].values()))['pending'],1)
        second = await self.start('adaptive',first.snapshot())
        self.assertEqual(second.direction.summary(), before)
        await second.decide(item,[2,101])
        await second.experience(['sample',1],task=True,success=True)
        bank = next(iter(second.direction.banks.values()))
        self.assertEqual(bank.count['settled'],2)
        self.assertFalse(bank.pending)
        self.assertAlmostEqual(bank.total[0],.98*(second.engine.decisions.episodes.discount-.01)+1)

    async def test_opt_in_only_and_context_has_no_policy_votes(self):
        for variant in ['reference','context']:
            learner = await self.start(variant)
            for t in range(2):
                await learner.decide(dict(stream='playground',actions=['a'],sensors=[0]),[t,100+t])
                result = await learner.experience(['signal',0])
            if variant=='reference':
                self.assertNotIn('controller',result)
                self.assertIsNone(learner.direction)
            else:
                self.assertEqual(result['controller']['scopes'],{})
                self.assertEqual(result['forecast']['comparison']['paired'],True)


class Compaction(unittest.TestCase):
    def test_repack_reclaims_space_without_changing_learning(self):
        from unittest.mock import patch
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        student = Student(db)
        with db:
            db.execute("INSERT INTO play_exposure VALUES ('x','y',7)")
            db.execute('CREATE TABLE scratch (id INTEGER PRIMARY KEY, payload BLOB)')
            db.execute('INSERT INTO scratch(payload) VALUES (zeroblob(2000000))')
            db.execute('DROP TABLE scratch')
        before = len(db.serialize())
        with patch('pattern_lab.resident_worker.MAX_MEMORY', before):
            self.assertTrue(student.compact())
            self.assertFalse(student.compact())
        self.assertLess(len(db.serialize()),before)
        self.assertEqual(db.execute('SELECT * FROM play_exposure').fetchall(),[('x','y',7)])
        self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0],'ok')


class IssuedForecast(unittest.IsolatedAsyncioTestCase):
    async def test_forecast_is_committed_before_observation_and_reuses_no_result(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        student = Student(db, 'elapsed')
        await student.engine.start()
        self.addAsyncCleanup(student.engine.stop)
        item = dict(stream='playground', sensors=[.3,.7], actions=['apply'], symbols=['color/green'])
        first = await student.decide(item, [2,101])
        self.assertFalse(first['anticipation']['known'])
        await student.experience(['change',0])
        next_ = await student.decide(item, [6,105])
        self.assertTrue(next_['anticipation']['known'])
        self.assertEqual(next_['anticipation']['expected'], ['change',0])
        result = await student.experience(['change',2])
        self.assertEqual(result['forecast']['expected'], next_['anticipation']['expected'])
        self.assertFalse(result['forecast']['correct'])
        self.assertFalse(result['controller']['scopes'])
