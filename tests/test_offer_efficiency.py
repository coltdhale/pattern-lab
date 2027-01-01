"""Keep cost in the choice and out of the external reward."""
from copy import deepcopy
import json
import random
import sqlite3
import unittest

from pattern_lab.offers import (FIELDS, OfferLearner, budget_inputs, estimate, initial, opportunity_charge,
                                learn, priced_value, surplus, validate, context_features, support_weight)


def option(work, loss, cost):
    vector = [0.] * len(FIELDS)
    vector[FIELDS.index('loss')] = loss
    vector[FIELDS.index('cost')] = cost
    return work,vector


class EfficiencyTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.learner = OfferLearner(self.db)
        self.profile = initial('calibrated')
        self.policy = dict(scale=.5,rate=10.,limit=.6)
        self.profile['budget'] = dict(version=1,examples=100,trees=[.1],policy=self.policy)
        self.learner.install(self.profile)

    def choose(self,offers):
        plan = {a:{} for a in offers}
        picked = self.learner.choose(offers,plan,random.Random(7))
        return picked,plan

    def test_cost_breaks_close_choices_but_clear_gain_can_win(self):
        menu = dict(small=option(1,.4,.1),large=option(8,.38,.3))
        winner,plan = self.choose(menu)
        self.assertEqual(winner,'small')
        self.assertGreater(plan['large']['offer']['estimate'],plan['small']['offer']['estimate'])
        menu['large'] = option(8,.05,.3)
        self.assertEqual(self.choose(menu)[0],'large')
        self.assertEqual(self.choose(dict(z=menu['large'],a=menu['small']))[0],'z')
        self.assertEqual(self.choose(dict(only=menu['small']))[0],'only')

    def test_utility_is_not_used_as_a_feedback_label(self):
        menu = dict(a=option(1,.4,.1),b=option(8,.05,.3))
        winner,plan = self.choose(menu)
        trace = plan[winner]['offer']
        self.assertNotEqual(trace['estimate'],plan[winner]['utility'])
        self.assertAlmostEqual(trace['adjustment'],.05)
        self.assertAlmostEqual(trace['estimate'],estimate(self.profile,trace['inputs'],.05))
        expected = deepcopy(self.profile)
        learn(expected,trace['inputs'],-1.,.05)
        with self.db:
            self.learner.observe(trace,-1.)
        self.assertEqual(OfferLearner(self.db).read(),expected)

    def test_information_preserves_a_strong_case_for_more_work(self):
        menu = dict(first=option(1,.4,.1),second=option(8,.3,.3))
        self.policy['information'] = True
        self.learner.install(self.profile)
        self.assertEqual(self.choose(menu)[0],'first')
        menu['second'][1][FIELDS.index('information')] = .8
        self.assertEqual(self.choose(menu)[0],'second')
        vectors = [v for w,v in menu.values()]
        self.assertEqual(opportunity_charge(vectors),opportunity_charge(vectors[::-1]))
        self.assertEqual(opportunity_charge([option(0,1.,0.)[1]]),1.)

    def test_support_controls_both_penalty_and_adjustment(self):
        menu = dict(first=option(1,.4,.1),second=option(8,.38,.3))
        vectors = [v for _,v in menu.values()]
        self.assertEqual(context_features(vectors),context_features(vectors[::-1]))
        self.assertEqual(context_features(vectors),context_features(vectors*2))
        for sign in (-1,1):
            support = [sign*2.]*6
            self.profile['budget']['support'] = support
            self.learner.install(self.profile)
            action,plan = self.choose(menu)
            expected = support_weight(support,vectors)
            self.assertAlmostEqual(plan[action]['offer']['adjustment'],.05*expected)
            self.assertEqual(action,'first' if sign>0 else 'second')
        self.profile['budget']['support'] = [[16,.25,.2,.1]]
        with self.assertRaises(ValueError):
            validate(self.profile)

    def test_invariance_and_range(self):
        x = option(7,.1,.2)
        competitors = [option(1,.4,.1),option(5,.2,.16)]
        self.assertEqual(budget_inputs(x,competitors),budget_inputs(x,competitors[::-1]))
        for rivals in ([],[x],competitors):
            self.assertTrue(all(-1<=v<=1 for v in budget_inputs(x,rivals)))
        self.assertEqual(priced_value(.8,.9,0.),.8)
        self.assertLess(priced_value(.8,.9,3.),priced_value(.8,.1,3.))
        self.assertAlmostEqual(surplus(1.,.2,.6,self.policy),.5)

    def test_no_implicit_replacement_or_invalid_budget(self):
        legacy = initial('calibrated')
        validate(legacy)
        self.assertEqual(self.learner.seed_once(legacy),'preserved')
        self.assertEqual(self.learner.read(),self.profile)
        for changes in (dict(trees=[]),dict(price=1.),dict(examples=-2),dict(version=9),
                        dict(policy=dict(self.policy,limit=-1.)),
                        dict(policy=dict(self.policy,rate=float('nan'))),
                        dict(policy=None),dict(trees=[[100,.5,.2,.3]])):
            budget = dict(self.profile['budget'],**changes)
            with self.assertRaises(ValueError):
                self.learner.install(dict(self.profile,budget=budget))

    def test_exact_anchor_can_gain_a_correction_but_updated_weights_survive(self):
        anchor = initial('calibrated')
        self.learner.install(anchor)
        self.assertEqual(self.learner.seed_once(self.profile),'extended')
        self.assertEqual(self.learner.seed_once(self.profile),'preserved')
        self.assertEqual(self.learner.read(),self.profile)
        anchor['weights'][2] += .05
        self.learner.install(anchor)
        self.assertEqual(self.learner.seed_once(self.profile),'preserved')
        self.assertEqual(self.learner.read(),anchor)

    def test_worker_preserves_memory_when_installing_an_extension(self):
        from pattern_lab.resident import Worker
        self.learner.install(initial('calibrated'))
        self.db.commit()
        image = self.db.serialize()
        self.profile['budget']['policy']['information'] = True
        for status in ('extended','preserved'):
            worker = Worker(image,'relational',offer_seed=json.dumps(self.profile).encode())
            try:
                self.assertEqual(worker.offer_status,status)
                image = worker.call('save')
            finally:
                worker.close()
        self.db.deserialize(image)
        self.assertEqual(OfferLearner(self.db).read(),self.profile)


class RenewalTests(unittest.TestCase):
    def test_unknown_control_is_retried_after_drift_without_a_special_reward(self):
        from types import SimpleNamespace
        from pattern_lab.central import CAPACITY, Central, initial
        for seed in (3,7,19):
            rng = random.Random(seed)
            codes = [str(n) for n in rng.sample(range(30),9)]
            old,hidden = codes[:2]
            system = Central(initial())
            # A stale model has high local support for all but the familiar
            # action. The external payoff stays identical after the change.
            model = SimpleNamespace(allowance=lambda a,_: .34 if a==old else .08)
            stock = 0
            recovery = []
            choices = []
            for step in range(CAPACITY*3):
                system.begin('familiar',False)
                system.investigations = model
                scores = system.rank(codes)
                top = max(r['score'] for r in scores.values())
                choice = rng.choice([a for a,r in scores.items() if r['score']==top])
                system.issue(choice)
                stock = min(1,stock+.4) if choice==hidden else max(0,stock-.02)
                if stock>0 and choice==hidden:
                    recovery.append(step)
                choices.append(choice)
                system.confirm(-.1,dict(site=None,scene=[],response=[stock]))
            self.assertEqual(set(choices),set(codes))
            self.assertLess(recovery[0],CAPACITY)
            self.assertGreater(len(recovery),1)
            self.assertGreater(choices.count(old),len(choices)//2)
            self.assertLess(choices.count(hidden),len(choices)//8)

    def test_staleness_uses_only_confirmed_controls_and_one_allowance(self):
        from pattern_lab.central import CAPACITY, renew_uncertainty
        rows = [dict(action='used')]*CAPACITY
        self.assertEqual(renew_uncertainty(rows,'other',.1),1.)
        self.assertEqual(renew_uncertainty(rows,'used',.2),.2)
        self.assertEqual(renew_uncertainty(rows+rows,'other',.3),1.)
        self.assertEqual(renew_uncertainty(rows+[dict(action='other')],'other',.1),.1)
