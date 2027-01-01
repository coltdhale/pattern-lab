"""Checks for the offline adapters. Run with PYTHONPATH=.. from ucee."""
import asyncio
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import AsyncMock

from .capability_study import discovery
from .kev_panel import Kev, combined
from .offer_cycle import choose, fork
from .offer_overlap import signature
from .calibrate import calibrate
from pattern_lab.isolation import send
from pattern_lab.offers import OfferLearner, estimate, initial
from pattern_lab.resident import read_checkpoint


class TransferChecks(TestCase):
    def test_new_image_restores_parameters_and_leaves_source_alone(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            original, candidate = root/'old.kev',root/'new.kev'
            db = sqlite3.connect(':memory:')
            self.addCleanup(db.close)
            db.execute('CREATE TABLE old_memory (n INTEGER)')
            db.execute('INSERT INTO old_memory VALUES (42)')
            db.commit()
            with original.open('xb') as stream:
                send(stream,b'{"version":1,"events":73}')
                send(stream,db.serialize())
            before = original.read_bytes()
            model = initial('linear')
            fork(original,candidate,model,root)
            with candidate.open('rb') as stream:
                meta,image = read_checkpoint(stream)
            self.assertEqual(meta['events'],73)
            db.deserialize(image)
            self.assertEqual(db.execute('SELECT n FROM old_memory').fetchone()[0],42)
            self.assertEqual(OfferLearner(db).read(),model)
            with self.assertRaises(FileExistsError):
                fork(original,candidate,model,root)
            self.assertEqual(original.read_bytes(),before)

    def test_no_promotion_on_a_hard_failure(self):
        def report(count,hard):
            return dict(kev=dict(passed=count,hard=hard,offerSuccesses=123))
        self.assertEqual(choose({'x':report(642,[]),'y':report(643,['miss'])}),'x')
        self.assertIsNone(choose({'z':report(400,['miss'])}))

    def test_calibration_fits_residuals_with_bounded_trees(self):
        m = initial('calibrated')
        x = [0.]*len(m['weights'])
        y = [1.]*len(x)
        # Separate groups of examples where the original estimates are wrong.
        m['weights'] = [0.]*len(x)
        calibrate(m,[(x,1.),(y,-1.)]*100)
        self.assertGreater(estimate(m,x),.5)
        self.assertLess(estimate(m,y),-.5)
        self.assertEqual(len(m['trees']),16)

    def test_overlap_ignores_alias_order_but_keeps_work(self):
        a,b = (3,[.5]), (1,[.2])
        self.assertEqual(signature([a,b]),signature([b,a]))
        self.assertNotEqual(signature([a,b]),signature([a,(2,[.2])]))

    def test_only_eligible_anonymous_features_cross_the_boundary(self):
        learner = SimpleNamespace(decide=AsyncMock(return_value={'action':'k0'}))
        formula = SimpleNamespace(generator=None,score=None)
        ledger = [(1234., 2, 'secret'+str(i), (.5,)*13) for i in range(121)]
        with asyncio.Runner() as runner:
            _,work,chosen = Kev(learner,runner,formula,7).rank(ledger)
        self.assertIn(chosen,{x[2] for x in ledger})
        self.assertEqual(work,2)
        self.assertEqual(learner.decide.await_count,9)
        for args in learner.decide.await_args_list:
            item = args.args[0]
            self.assertLessEqual(len(item['symbols']),256)
            self.assertNotIn('secret',json.dumps(item))
            self.assertNotIn('1234',json.dumps(item))

    def test_any_seed_failure_counts_and_common_tasks_are_removed(self):
        def score(failure):
            return dict(sharedPassed=2,forced=1,synthesis=1,
                        kev=dict(failed=[failure],hard=[],passed=1,
                                 families={'f':dict(steps=5,successful=4)}))
        result = combined([score('a'),score('b')],'kev',
                          [dict(id=i,axis='one') for i in ('a','b')])
        self.assertEqual(result['passed'],0)
        self.assertEqual(result['offerTrials'],6)
        self.assertEqual(result['offerSuccesses'],4)

    def test_chronological_formula_excludes_overlapping_targets(self):
        samples = [([.1,.8],.8)]*60
        study = discovery(samples,8)
        self.assertEqual((study['train'],study['purged'],study['evaluated']),(33,7,20))
        self.assertEqual(study['loss'],0.)
        # Reversing only the evaluation outcomes cannot select another tree.
        altered = discovery(samples[:40]+[([.1,.8],.1)]*20,8)
        self.assertEqual(altered['expression'],study['expression'])
        self.assertGreater(altered['loss'],altered['baseline'])
