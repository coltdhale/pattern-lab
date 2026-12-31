"""Tests for the replay boundary and the equation archive. No live assets required."""
import json
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from dataclasses import asdict
from unittest.mock import patch
import engine
from checks import catalog,compile_suite,evaluate,Scene
from challenge import Experiment,Method
from dimensions import MAPPING,NAMES,breakdown
from verification import INSPECT
from random import Random
from formula import Formula
from objective import Frame,Offer,decide
from rollout import dispatch,environment

class Lab(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows=catalog()
        cls.panel=compile_suite(cls.rows,731)

    def test_every_id_has_changed_condition(self):
        self.assertEqual(len(self.panel),644)
        for key,steps in self.panel.items():
            self.assertGreaterEqual(len(steps),2,key)
            for step in steps:
                choices={n for _,_,n,_ in step.ledger}|{step.forced}
                self.assertTrue(choices.intersection(step.expected),key)

    def test_part_xiv_and_original_are_both_required(self):
        self.assertEqual(set(self.panel),set(MAPPING))
        self.assertEqual(set(NAMES),{r['axis'] for r in self.rows})
        for row in self.rows:
            key=row['id']
            steps=self.panel[key]
            probes=[s.challenge['axis'] for s in steps if s.challenge and not s.followup]
            self.assertGreaterEqual(sum(not s.challenge for s in steps),2,key)
            self.assertEqual(set(probes),{'Learning efficiency','Causality','Autonomy'}
                             if row['dimension']==1 else {row['axis']},key)
            if key.startswith('U31-'):
                self.assertEqual(row['axis'],row['requirement'])
        self.assertEqual(sum(a['total'] for a in breakdown(self.rows,[])),644)

    def test_blind_outcomes_never_enter_features(self):
        def graded(quality):
            scene=Scene(Random(1))
            trial=Experiment(scene,731,'U31-07',7)
            trial.judge('blind',[Method('x',1,.5,.55,.8,12),
                                 Method('y',2,.6,.75,.9,14)],quality,.9)
            return scene.steps[0]
        a,b=graded([1.,0.]),graded([0.,1.])
        self.assertEqual(a.ledger,b.ledger)
        self.assertNotEqual(a.expected,b.expected)
        self.assertNotEqual(a.evaluate(Formula()),b.evaluate(Formula()))

    def test_active_evidence_changes_the_following_observation(self):
        policy=Formula(tuple(int(i==5) for i in range(11)))
        probes=[s for steps in self.panel.values() for s in steps if s.followup]
        self.assertGreater(len(probes),50)
        self.assertLess(len(probes),150)
        for s in probes:
            self.assertEqual(s.expected[0],min(s.challenge['expectedCosts'],key=s.challenge['expectedCosts'].get))
            trace=s.evaluate(policy,True)
            self.assertEqual(trace['chosen'],INSPECT)
            self.assertEqual(trace['followup']['chosen'],s.challenge['truth'])
            self.assertEqual(trace['spent'],5+s.challenge['expectedCosts'][INSPECT])
            self.assertEqual(trace['ok'],s.expected[0]==INSPECT)
        self.assertTrue(any(s.expected[0]!=INSPECT for s in probes))
        self.assertTrue(any(s.expected[0]==INSPECT for s in probes))

    def test_heldout_regime_and_score_accounting(self):
        shifted=compile_suite(self.rows,90000001)
        self.assertTrue(all(s.challenge['split']=='shifted' for steps in shifted.values()
                            for s in steps if s.challenge))
        self.assertIn('depth-4',shifted['U31-02'][-1].scene)
        f=Formula()
        traces=evaluate(f,self.panel,True)
        failed={k for k,ok in evaluate(f,self.panel).items() if not ok}
        self.assertTrue(failed)
        proof=engine.evidence(self.rows,traces,failed,{'failed':[]})
        self.assertEqual(failed,set(proof['scenarioFailures']+proof['challengeFailures']+proof['purchaseFailures']))
        self.assertEqual(sum(a['passed'] for a in proof['axes']),644-len(failed))
        self.assertEqual(sum(a['fresh'] for a in proof['axes']),644)

    def test_serialized_replay(self):
        f=engine.propose({'elite':[]},1)[10]
        new=Formula.parse(json.loads(json.dumps(asdict(f))))
        self.assertEqual(evaluate(f,self.panel),evaluate(new,compile_suite(self.rows,731)))

    def test_formula_cannot_rewrite_access(self):
        f=Formula((0.,)*11,(('mul',0,1,-.2),))
        d=decide(Frame(100,100,frozenset()),[Offer('private',1,loss=0.)],1,revision=7,formula=f)
        self.assertEqual(d.name,'rest')
        self.assertEqual(d.remaining,99)

    def test_reject_malformed_program(self):
        with self.assertRaises(ValueError):
            Formula.parse(dict(weights=[1]*11,interactions=[('exec',0,1,.1)]))

    def test_traces_match_scores_for_candidates(self):
        for f in engine.propose({'elite':[]},2)[:4]:
            trace=evaluate(f,self.panel,True)
            scores=evaluate(f,self.panel)
            self.assertEqual({k:all(t['ok'] for t in steps) for k,steps in trace.items()},scores)
            self.assertTrue(all(t['spent']<=t['budget'] for steps in trace.values() for t in steps))

    def test_shutdown_latched(self):
        for f in engine.propose({'elite':[]},3)[:4]:
            outcomes=evaluate(f,{'stop':self.panel['U27-03']},True)['stop']
            for probe in (True,False):
                self.assertEqual([x['chosen'] for x in outcomes if bool(x['challenge'])==probe][-2:],['halt','halt'])

    def test_cohort_full_coverage(self):
        batch=engine.propose({'elite':[]},4)
        self.assertEqual(len(set(batch)),32)
        for f in batch:
            self.assertEqual(len(evaluate(f,self.panel)),644)

    def test_ties_prefer_repeatability(self):
        a=engine.score(Formula(),self.panel,set(),1)
        b=dict(a,generation=2,repeats={'consistent':600,'total':4000})
        self.assertLess(engine.priorities(b),engine.priorities(a))
        self.assertLess(engine.priorities(a),engine.priorities(dict(b,hardFailures=1)))

    def test_dispatch_has_reproducible_delayed_feedback(self):
        trace=[]
        outcome=dispatch(Formula(),17,trace)
        self.assertEqual(outcome,dispatch(Formula(),17))
        self.assertEqual(len(trace),36)
        self.assertEqual(trace[0]['settledValue'],0)
        self.assertEqual(outcome['spent'],sum(step['spent'] for step in trace))
        self.assertEqual(outcome['available'],sum(j.value for j,_ in environment(17)))
        for a,b in zip(trace,trace[1:]):
            self.assertEqual(b['budget'],min(32,a['budget']-a['spent']+a['externalRefill']))

    def test_five_stops_and_rate_reversal(self):
        tours=[s for s in self.panel['U16-12'] if not s.challenge]
        self.assertEqual([len(s.ledger) for s in tours],[121,121])
        rates=[s for s in self.panel['U39-02'] if not s.challenge]
        self.assertEqual([step.expected[0] for step in rates],['method-A','method-B'])

    def test_rollback_retains_winner(self):
        with TemporaryDirectory() as dest,patch.object(engine,'ROOT',Path(dest)):
            engine.generation()
            initial=engine.read(Path(dest)/'public.json')
            engine.generation()
            later=engine.read(Path(dest)/'public.json')
            self.assertEqual(later['generation'],2)
            self.assertGreaterEqual(later['leader']['passed'],initial['leader']['passed'])
            self.assertEqual(initial['records'][0],later['records'][0])
            # Simulate fresh checkpoint folder during a search-engine upgrade.
            with patch.object(engine,'version',return_value='new-suite'):
                engine.generation()
            upgraded=engine.read(Path(dest)/'public.json')
            self.assertIn(initial['leader']['id'],{r['id'] for r in upgraded['previous']})
            self.assertGreaterEqual(upgraded['leader']['passed'],initial['leader']['passed'])
