"""Disposable regressions for one central decision and delayed body feedback."""
import base64
import json
import random
import sqlite3
import unittest

from pattern_lab import central, village
from pattern_lab.embodiment import BodyMemory, context
from pattern_lab.live_intentions import anchor
from pattern_lab.resident import check_decision
from pattern_lab.resident_worker import Student


def frame(**changes):
    raw = dict(protocol=2,tick=1,applied=0,retina=base64.b64encode(bytes(960)).decode(),
               ears=[0.]*6,sight=[],flow=[0.,0.,0.],grounded=True,contact=False,energy=.5,
               left=12,front=12,right=12,stage=0,item='Empty',deliveries=0,daylight=.5,rain=0.)
    return dict(raw,**changes)


def observe(policy, action, reward, *, reset=False):
    policy.begin('here',reset)
    policy.offer(action,'forecast',.25)
    policy.rank(['a','b'])
    policy.issue(action)
    return policy.confirm(reward,dict(site='s',scene=[],response=[0.]))


class CentralTests(unittest.TestCase):
    def test_repeated_proposals_do_not_create_extra_confidence(self):
        dependable = dict(gain=1.,recent=.1,cross=2.,square=3.)
        quality = {'x':dependable,'alias':dependable}
        single = {'x':.9}
        duplicate = dict(single,alias=.9)
        self.assertEqual(central.blend(.1,single,central.weights(single,quality)),
                         central.blend(.1,duplicate,central.weights(duplicate,quality)))
        self.assertFalse(central.weights(single,{}))
        self.assertEqual(central.coefficient(dict(dependable,recent=-.1)),0.)

    def test_unexpected_landing_is_visible_to_earlier_choices_only_once(self):
        policy = central.Central(central.initial())
        for action in 'abb':
            observe(policy,action,0.)
        self.assertFalse(policy.d['quality'])
        # Simulate a database round trip before the last required receipt.
        policy = central.Central(json.loads(json.dumps(policy.d)))
        report = observe(policy,'b',.9)
        self.assertEqual(report['graded'],1)
        self.assertEqual(policy.d['history'][0]['action'],'a')
        self.assertAlmostEqual(policy.d['history'][0]['target'],.9*central.WEIGHTS[-1]/central.MASS)
        self.assertEqual(policy.d['quality']['forecast']['n'],1)
        with self.assertRaises(ValueError):
            policy.confirm(.9,{})
        report = observe(policy,'a',.9,reset=True)
        self.assertEqual((report['graded'],report['censored']),(1,3))

    def test_passive_effect_does_not_prefer_the_motor_at_landing(self):
        policy = central.Central(central.initial())
        for a in ('a','b'):
            policy.d['history'].append(dict(action=a,previous=['air'],context='here',
                reward=.6,target=.25,prior=0.,scene=[],site='s',response=[]))
        policy.d['previous'] = ['air']
        policy.begin('here',False)
        for a in ('a','b'):
            policy.recall(a,'s',lambda _:0.,None)
            self.assertEqual(policy.proposals[a]['history'],policy.prior)
        self.assertEqual(policy.span,1)
        self.assertAlmostEqual(policy.passive,.6)

    def test_shadow_cannot_change_scores_or_consume_a_tie_break(self):
        rng = random.Random(5)
        before = rng.getstate()
        policy = central.Central(central.initial())
        policy.begin('test',False)
        options = {a:dict(value=.1,immediate=.1,score=n) for n,a in enumerate(('a','b'))}
        original = json.dumps(options)
        self.assertIsNone(policy.consider(options,rng,active=False,research=None,
                                          specialists=None,prospective=None))
        self.assertEqual(json.dumps(options),original)
        self.assertEqual(rng.getstate(),before)

    def test_battery_cannot_directly_change_reward_or_a_cold_action_score(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        for low,high in ((0.,.05),(.8,.7)):
            item = village.senses(frame(energy=low))
            body = BodyMemory(db)
            body.begin(item,'active')
            scores = body.central.rank(item['actions'])
            self.assertEqual(len(set(row['score'] for row in scores.values())),1)
            self.assertIsNone(village.physical_effect(frame(energy=low),frame(energy=high)))
            body.central.issue('m4')
            evidence = body.confirm(village.senses(frame(energy=high))['sensors'],-.1)
            village.check_agency(evidence,'m4')
            self.assertEqual(body.central.d['pending'][0]['reward'],-.1)
            with self.assertRaises(ValueError):
                village.check_agency(dict(evidence,goal='recover'),'m4')

    def test_rotation_and_labels_do_not_manufacture_a_new_place(self):
        start = village.senses(frame())
        pose = village.integrate([0.,0.,0.,0.],[0.,0.,.5])
        turned = village.senses(frame(left=24,right=2),pose)
        self.assertEqual(anchor(start),anchor(turned))
        self.assertNotEqual(start['sensors'][34:38],turned['sensors'][34:38])
        self.assertEqual(start,village.senses(frame(goal='hidden',item='Seed',stage=1,x=12)))
        noise = village.senses(frame(ears=[.95]*6))
        self.assertEqual(context(start['sensors']),context(noise['sensors']))
        self.assertNotEqual(anchor(start),anchor(village.senses(frame(),village.integrate(pose,[0.,.4,0.]))))

    def test_unconfirmed_commands_and_wrong_revisions_do_not_settle(self):
        f = frame(protocol=3,body='a'*32,organs=[.1]*6,revision=50)
        self.assertTrue(village.valid(f))
        self.assertFalse(village.valid(dict(f,organs=[.4]*5)))
        ack = dict(f,tick=2,revision=51,applied=44)
        self.assertTrue(village.acknowledges(f,ack,44))
        for changed in (dict(body='b'*32),dict(revision=50),dict(revision=52),dict(applied=43)):
            self.assertFalse(village.acknowledges(f,dict(ack,**changed),44))


class IntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def test_central_alone_selects_and_receipts_survive_checkpoint(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        student = Student(db,'relational',discover=True,mixture='active')
        student.explorer.delayed.mode = student.explorer.senses = 'active'
        student.set_research('active')
        student.body_mode = 'active'
        await student.engine.start()
        try:
            for t in range(8):
                item = village.senses(frame(energy=.1+t*.01))
                decision = await student.decide(item,[t,t])
                action = check_decision(decision,item['actions'],item['sensors'])
                self.assertEqual(decision['votes'][action],max(decision['votes'].values()))
                self.assertFalse(decision['routing_trial']['changed'])
                self.assertIn(decision['purpose']['category'],('evaluation','uncertainty'))
                after = village.senses(frame(energy=.11+t*.01))
                result = await student.experience(None,after=after['sensors'])
                self.assertEqual(result['reward'],-.1)
                village.check_agency(result['agency'],action)
            student.persist()
            restored = BodyMemory(db)
            self.assertEqual(restored.central.d,student.body.central.d)
            self.assertEqual(restored.central.d['graded'],5)
        finally:
            await student.engine.stop()
