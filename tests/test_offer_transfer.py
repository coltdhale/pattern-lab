"""Option binding and reward attribution without simulator or assessment data."""
import json
import math
import random
import sqlite3
import unittest

from pattern_lab.offers import FIELDS, OfferLearner, decode, features, initial, learn, validate
from pattern_lab.resident import Worker, check_decision
from pattern_lab.resident_worker import Student


def vector(loss, novelty=0.):
    return tuple(loss if f=='loss' else novelty if f=='novelty' else 0. for f in FIELDS)


def menu(options, named=False):
    symbols = []
    for name, attributes in options.items():
        symbols.append(f'{name}/work/1')
        keys = FIELDS if named else range(len(FIELDS))
        symbols.extend(f'{name}/{k}/{x}' for k,x in zip(keys,attributes,strict=True))
    return dict(stream='offers',actions=list(options),symbols=symbols,reset_context=True)


class OfferTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.policy = OfferLearner(self.db)

    def choose(self, item):
        offers = decode(item)
        return self.policy.choose(offers,{a:{} for a in offers},random.Random(1))

    def test_relabel_permute_and_reverse(self):
        a,b = vector(.3),vector(.7)
        trial = menu({'raise':b,'lower':a})
        self.assertEqual(self.choose(trial),'lower')
        renamed = menu({'x':a,'y':b},True)
        random.Random(73).shuffle(renamed['symbols'])
        self.assertEqual(self.choose(renamed),'x')
        self.assertEqual(self.choose(menu({'x':b,'y':a})),'y')
        self.assertIsNone(decode(dict(renamed,stream='playground')))

    def test_malformed_attributes_cannot_create_extra_actions(self):
        item = menu({'one':vector(.2),'two':vector(.3)})
        fields = item['symbols']
        for symbols in (fields[1:],fields+fields[:1],fields+['fake/work/1'],
                        ['one/work/-1']+fields[1:],fields[:-1]+['two/12/nan']):
            with self.assertRaises(ValueError):
                decode(dict(item,symbols=symbols))

    def test_comparisons_depend_on_competitors_and_ignore_order(self):
        a,b,c = vector(.4),vector(.6),vector(.1)
        one = features('relative',a,[b,c])
        self.assertEqual(one,features('relative',a,[c,b]))
        self.assertNotEqual(one,features('relative',a,[b]))
        self.assertEqual(features('linear',a,[b]),features('linear',a,[c]))
        self.assertTrue(all(math.isfinite(x) for x in features('relative',a,[a])))

    def test_learner_can_reverse_its_prior_without_memorizing_controls(self):
        a,b = vector(.4,.1),vector(.6,.9)
        model = initial('relative')
        for _ in range(30):
            learn(model,features('relative',a,[b]),-1.)
            learn(model,features('relative',b,[a]),1.)
        self.policy.install(model)
        self.assertEqual(self.choose(menu({'red':vector(.58,.8),'blue':vector(.42,.2)})),'red')
        self.assertEqual(OfferLearner(self.db).read(),model)

    def test_reject_mismatched_or_unbounded_profiles(self):
        model = initial('calibrated')
        bad = ([0,0.,0.,0.],)
        for update in (dict(weights=[]),dict(fields=list(reversed(FIELDS))),
                       dict(trees=[[-1,.5,1.,-1.]]),dict(trees=list(bad)*17),
                       dict(trees=[float('nan')]),dict(mode='unknown')):
            with self.assertRaises(ValueError):
                validate(dict(model,**update))

    def test_update_rolls_back_with_the_receipt(self):
        before = self.policy.read()
        trace = dict(mode='relative',inputs=features('relative',vector(.4),[vector(.8)]))
        with self.assertRaises(RuntimeError):
            with self.db:
                self.policy.observe(trace,-1.)
                raise RuntimeError
        self.assertEqual(self.policy.read(),before)

    def test_seed_is_installed_only_on_first_restore(self):
        self.db.execute('CREATE TABLE retained (data INTEGER)')
        self.db.execute('INSERT INTO retained VALUES (92)')
        self.db.commit()
        image = self.db.serialize()
        for mode, receipt in [('calibrated','installed'),('linear','preserved')]:
            worker = Worker(image, 'relational', offer_seed=json.dumps(initial(mode)).encode())
            try:
                self.assertEqual(worker.offer_status,receipt)
                image = worker.call('save')
            finally:
                worker.close()
        self.db.deserialize(image)
        self.assertEqual(OfferLearner(self.db).read(),initial('calibrated'))
        self.assertEqual(self.db.execute('SELECT data FROM retained').fetchone()[0],92)


class FeedbackTests(unittest.IsolatedAsyncioTestCase):
    async def test_feedback_once_and_no_training_from_the_next_menu(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        kev = Student(db,'relational',discover=True,mixture='active')
        agent = kev.engine.decisions.offers
        await kev.engine.start()
        try:
            first = menu({'left':vector(.6),'right':vector(.2)})
            result = await kev.decide(first,(1,1))
            self.assertEqual(check_decision(result,first['actions']),'right')
            self.assertEqual(result['strategy'],'offers')
            last = kev.last
            kev.persist()
            saved = db.execute('SELECT evidence FROM live_decisions WHERE id=?',(last[1],)).fetchone()
            trace = json.loads(saved[0])['offer']
            self.assertEqual(trace['inputs'],features('relative',vector(.2),[vector(.6)]))
            self.assertEqual(agent.read()['observations'],0)
            await kev.rate(1.,True,True)
            after = agent.read()
            self.assertEqual(after['observations'],1)
            await kev.engine.feedback(*last,1.,terminal=True,success=True)
            with self.assertRaises(ValueError):
                await kev.engine.feedback(*last,-1.,terminal=True,success=False)
            for tick in range(2,6):
                await kev.decide(first,(tick,tick))
            self.assertEqual(agent.read(),after)
            self.assertEqual(agent.calls,5)
        finally:
            await kev.engine.stop()
