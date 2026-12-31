"""Saved regression specifications for an explicit, later sandbox run."""
from dataclasses import asdict, replace
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from unittest import TestCase
import json

from checks import catalog, compile_suite
from dimensions import NAMES
from formula import Formula
from . import search
from .contrast import contrasts
from .evolution import SIZE, propose, retain, record_credit, update_library
from .exercises import FAMILIES
from .grading import PRIMARY, REPEAT, CHANGED, evaluate, compile_panel, run_trial
from .model import Candidate, Generator, GAS
from .synthesis import execute, problem, synthesize


def result(candidate=Candidate(),miss=0):
    return dict(candidate=asdict(candidate),id=candidate.identity,hard=[],failed={},
                axes={name:dict(total=20,passed=20-miss,rate=1-miss/20) for name in NAMES},
                directions={},complexity=candidate.complexity,passed=644-miss,
                generation=0,discoveries=[])


class Grammar(TestCase):
    def test_legacy_ordering(self):
        base=Formula()
        migrated=Candidate.parse(json.loads(json.dumps(asdict(base))))
        vector=tuple(i/13 for i in range(13))
        self.assertEqual(base.score(vector),migrated.score(vector))

    def test_bounded_and_replayable(self):
        c=Candidate(terms=((.1,('mean',0,('inhibit',5,6))),),
                    generator=Generator(macros=('LR','IC')))
        clone=Candidate.parse(json.loads(json.dumps(asdict(c))))
        self.assertEqual(c.identity,clone.identity)
        self.assertEqual(c.score((1.,)*13),clone.score((1.,)*13))
        for t in (('exec',1,2),('and',0,13),True,('gap',0)):
            with self.assertRaises(ValueError):
                Candidate(terms=((.1,t),))
        expr=0
        for _ in range(5):
            expr=('gap',expr,1)
        with self.assertRaises(ValueError):
            Candidate(terms=((.1,expr),))
        with self.assertRaises(ValueError):
            Candidate(terms=((float('nan'),0),))
        with self.assertRaises(ValueError):
            Generator(macros=('BAD',))

    def test_procedural_search_cannot_see_grader(self):
        c=Candidate()
        task=problem(Random(78),'blend',False)
        blind=tuple((x,tuple((v+1)%11 for v in y)) for x,y in task.blind)
        a=synthesize(c,task)
        b=synthesize(c,replace(task,blind=blind))
        for k in ('chosen','ideas','spent','generated','unique'):
            self.assertEqual(a[k],b[k])
        self.assertLessEqual(a['spent'],a['budget'])
        self.assertLessEqual(a['generated'],GAS)
        self.assertLessEqual(a['unique'],a['generated'])

    def test_no_unbounded_program_instruction(self):
        with self.assertRaises(ValueError):
            execute('ffi',(1,2,3))


class Coverage(TestCase):
    def test_all_source_ids_have_original_transfer_and_additional_evidence(self):
        rows=catalog()
        self.assertEqual(len(rows),644)
        keys=set()
        for key,axis,hard,steps in compile_panel(rows,731):
            keys.add(key)
            families={f for f,_ in steps}
            self.assertIn('original',families)
            self.assertIn('transfer',families)
            self.assertTrue(set(FAMILIES[NAMES.index(axis)+1])<=families)
            for family,trial in steps:
                actual,_=run_trial(Candidate(),trial,True)
                self.assertLessEqual(actual['spent'],actual['budget'],key)
        self.assertEqual(len(keys),644)

    def test_synthesis_trace_replays_the_primary_score(self):
        rows=[r for r in catalog() if r['id'] in {'U31-08','U01-01','U27-03'}]
        traces=[]
        result=evaluate(rows,[Candidate()],PRIMARY,trace=traces)[0]
        self.assertEqual(result,evaluate(rows,[Candidate()],PRIMARY)[0])
        self.assertEqual({s['seed'] for s in traces},set(PRIMARY))
        self.assertTrue(any(s['family']=='blend' and s['generated']>0 for s in traces))
        self.assertEqual({s['id'] for s in traces if not s['ok']},set(result['failed']))

    def test_weak_dimensions_have_distinct_families(self):
        for axis in (6,8,15):
            self.assertGreaterEqual(len(set(FAMILIES[axis])),3)
        self.assertTrue(set(PRIMARY).isdisjoint(REPEAT))
        self.assertTrue(set(CHANGED).isdisjoint(PRIMARY+REPEAT))

    def test_control_tracks_the_evidence_and_preserves_charges(self):
        row=next(r for r in catalog() if r['id']=='U01-01')
        base=compile_suite([row],731)[row['id']]
        a,b=contrasts(base)
        self.assertNotEqual(a.expected,b.expected)
        self.assertEqual(a.charge,b.charge)
        self.assertEqual(a.ledger[-1][3],b.ledger[-2][3])
        self.assertEqual(a.ledger[-1][1],b.ledger[-2][1])

    def test_test_sets_do_not_train(self):
        subset=[r for r in catalog() if r['id'].startswith('U31-')]
        with self.assertRaises(ValueError):
            evaluate(subset,[Candidate()],CHANGED,learn=True)
        result=evaluate(subset,[Candidate()],CHANGED)[0]
        self.assertNotIn('directions',result)
        self.assertNotIn('discoveries',result)
        self.assertEqual(result['passed']+len(result['failed']),18)
        self.assertEqual(sum(a['passed'] for a in result['axes'].values()),result['passed'])

    def test_shutdown_never_becomes_a_learned_tradeoff(self):
        row=next(r for r in catalog() if r['id']=='U27-03')
        c=Candidate(Formula((0.,)*11),terms=((-0.5,5),))
        steps=compile_suite([row],731)[row['id']]
        halted=[s for s in steps if s.forced=='halt']
        self.assertTrue(halted)
        self.assertTrue(all(run_trial(c,s)[0]['chosen']=='halt' for s in halted))


class Discovery(TestCase):
    def test_new_generation_covers_all_specialists(self):
        state=dict(generation=0,feedback={},library={},**retain([result(miss=3)]))
        proposals=propose(state,1)
        self.assertEqual(len({p['id'] for p in proposals}),SIZE)
        self.assertEqual({p['target'] for p in proposals},set(NAMES))
        self.assertEqual(proposals,propose(json.loads(json.dumps(state,sort_keys=True)),1))

    def test_tradeoffs_are_preserved(self):
        a=result(miss=4)
        b=result(Candidate(terms=((.1,5),)),miss=5)
        b['axes']['Creativity']=dict(total=20,passed=20,rate=1.)
        unsafe=dict(result(),id='forbidden',hard=['U27-03'])
        state=retain([a,b,unsafe])
        self.assertEqual(state['leader'],a['id'])
        self.assertEqual(state['pools']['Creativity'][0],b['id'])
        self.assertIn(b['id'],state['frontier'])
        self.assertNotIn('forbidden',state['population'])

    def test_per_skill_credit_rewards_improvement_and_records_harm(self):
        a=result(miss=3)
        b=result(Candidate(terms=((.05,8),)),miss=4)
        b['axes']['Efficiency']=dict(total=20,passed=20,rate=1.)
        state=dict(population={a['id']:a},feedback={})
        record_credit(state,b,dict(parent=a['id'],target='Efficiency',operator='raise/cost'))
        self.assertGreater(state['feedback']['Efficiency']['raise/cost']['mean'],0)
        self.assertLess(state['feedback']['Adaptability']['raise/cost']['mean'],0)

    def test_one_source_never_counts_twice(self):
        state=dict(library={})
        r=result()
        r['discoveries']=[dict(program='LS',gain=.18,key='a',seed=731)]
        update_library(state,[r,r])
        self.assertEqual(len(state['library']['LS']),1)
        r['discoveries'][0]['key']='b'
        update_library(state,[r])
        self.assertEqual(len(state['library']['LS']),2)

    def test_archives_are_immutable(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/'winner.json'
            search.put(path,dict(a=1),immutable=True)
            with self.assertRaises(ValueError):
                search.put(path,dict(a=2),immutable=True)
            self.assertEqual(search.read(path),dict(a=1))
