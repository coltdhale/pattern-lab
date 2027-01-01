"""Test fitting, resource bounds and reversal without any benchmark labels."""
from copy import deepcopy
import json
from unittest import TestCase

from pattern_lab.offers import FIELDS, initial, log_odds, validate
from .budget_price import find_price, spend
from .budget_search import choose, proposals
from .fit_budget import reliability, rescale


class BudgetTests(TestCase):
    def test_price_holds_a_feasible_budget_and_reports_an_impossible_one(self):
        menus = [[(.7,.1,1),(.9,.15,2)]]*20
        self.assertEqual(find_price(menus,40),0.)
        fee = find_price(menus,20)
        self.assertGreater(fee,0)
        self.assertEqual(spend(menus,fee),20)
        with self.assertRaises(ValueError):
            find_price(menus,19)

    def test_rescaling_softens_overconfidence_and_preserves_anchor(self):
        profile = initial('calibrated')
        profile['trees'] = [[1,.3,.6,-.3]]
        saved = deepcopy(profile)
        beta = reliability([6.,6.,-6.,-6.],[1,0,0,0])
        self.assertGreater(beta,0.)
        self.assertLess(beta,1.)
        updated = rescale(profile,beta)
        x = [.6]*len(profile['weights'])
        self.assertAlmostEqual(log_odds(profile,x)*beta,log_odds(updated,x))
        self.assertEqual(profile,saved)
        validate(json.loads(json.dumps(updated)))

    def test_search_and_student_choose_the_same_option(self):
        from .budget_price import forecasts
        from pattern_lab.offers import OfferLearner
        import sqlite3
        from random import Random
        policy = dict(scale=.75,rate=4.,limit=.6)
        profile = initial('calibrated')
        profile['budget'] = dict(examples=70,trees=[[2,.5,.25,-.5]],version=1,policy=policy)
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        subject = OfferLearner(db)
        subject.install(profile)
        rng = Random(123)
        for _ in range(20):
            menu = [(j,[rng.random() for _ in FIELDS]) for j in range(5)]
            expected = choose(list(proposals(profile,menu)),policy)
            actual = subject.choose(dict(enumerate(menu)),{j:{} for j in range(5)},rng)
            self.assertEqual(actual,expected)
            self.assertEqual(len(next(forecasts(profile,[menu]))),len(menu))
