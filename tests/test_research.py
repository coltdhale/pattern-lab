"""Research never receives evaluator state or updates real memory in a dream."""
import copy
import sqlite3
import unittest
from unittest.mock import Mock, patch

from pattern_lab import body, farm, playground, resident
from pattern_lab.purpose import check_purpose, context_sample, purpose, record
from pattern_lab.replicas import discoveries, rehearse
from pattern_lab.research import Creative, Research, ROLES
from pattern_lab.resident_worker import Student


def sample(**kwargs):
    observation = dict(stream='playground', actions=['alpha','beta'], sensors=[0.,0.],
                       symbols=['mark'])
    return dict(observation, **kwargs)


def option(value=0.):
    return dict(score=value, utility=value, value=value, completion=value,
                exploration=0., progress=0., bonus=0., priority=0., repeat_cost=0.)


def step(research, action='alpha', reward=0., goal=None, done=None, reset=False):
    inputs = sample(goal=goal, reset_context=reset)
    research.begin(inputs)
    scores = {'alpha':option(), 'beta':option()}
    research.adjust(scores)
    report = research.commit(action,scores)
    research.observe(['effect', action],reward,done)
    return report


class ResearchTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.r = Research(self.db,'active')

    def test_private_stores_and_frozen_forecasts_survive_reopening(self):
        leads = set()
        for i in range(12):
            leads.add(step(self.r, action='beta' if i%3 else 'alpha', reward=.5)['lead'])
        self.assertEqual(leads,set(ROLES))
        self.r.save()
        self.assertEqual(self.db.execute('SELECT count(*) FROM research_memory').fetchone()[0],4)
        restored = Research(self.db,'active')
        self.assertEqual(restored.data,self.r.data)
        self.assertEqual(step(restored),step(self.r))
        self.assertEqual(restored.data,self.r.data)
        self.assertTrue(restored.models['creative'].memory)
        self.assertIsNot(restored.models['observer'].memory, restored.models['experimental'].memory)

    def test_shared_terminal_credit_and_censoring(self):
        for i in range(3):
            step(self.r,reward=.5)
        for i in range(12):
            step(self.r,goal='t',reward=-.01)
        self.assertFalse(self.r.models['observer'].memory)
        step(self.r,goal='t',reward=1.,done=True)
        self.assertFalse(self.r.pending)
        for _ in range(18):
            step(self.r,goal='t',reward=-.01)
        step(self.r,goal='t',reward=-1.,done=False)
        self.assertEqual(self.r.data['observer']['assigned']['local'][0],1)
        self.assertEqual(len(self.r.models['observer'].memory),32)
        self.assertEqual(self.r.models['observer'].memory[-1][-1],-1.)
        self.assertEqual(len(self.r.models["experimental"].frames),2)  # only the two free transitions
        step(self.r,goal='t')
        step(self.r,reset=True)
        self.assertEqual(len(self.r.pending),1)

    def test_analogy_reverses_and_splices_without_inventing_support(self):
        model = Creative({})
        model.memory.extend([['b','alpha','middle',False,.5],
                             ['c','middle','beta',False,.7],
                             ['d','gamma','alpha',False,-.4],
                             ['a','alpha','beta',False,.1]])
        def run(method):
            return model.generate(method,'a',['alpha'],['beta','gamma'],False)
        self.assertEqual(run('analogy'),({},None))
        self.assertEqual(run('reverse')[0],{'gamma':-.4})
        values, idea = run('splice')
        self.assertEqual(values, {'beta':.7})
        self.assertEqual(idea['action'],'beta')
        self.assertIsNone(run('splice')[1])
        self.assertEqual(model.generate('reverse','a',['alpha'],['gamma'],True),({},None))

    def test_active_gate_requires_evidence_and_loses_trust(self):
        r = self.r
        for _ in range(6):
            step(r, reward=.8)
        self.assertFalse(r.merge['free'])
        for _ in range(24):
            step(r, reward=.8)
        self.assertIn('observer/local', r.merge['free'])
        r.begin(sample())
        scores = {'alpha':option(), 'beta':option()}
        r.adjust(scores)
        self.assertGreater(scores['alpha']['research'],0)
        self.assertLessEqual(scores['alpha']['research'],.12)
        self.assertEqual(scores['beta']['research'],0)
        r.mode='shadow'
        scores = {'alpha':option(), 'beta':option()}
        r.adjust(scores)
        self.assertEqual(scores['alpha']['score'],0.)
        for _ in range(12):
            step(r,reward=-.8)
        self.assertNotIn('observer/local',r.merge['free'])

    def test_audit_reconstructs_score_and_distinguishes_probe(self):
        inputs=sample()
        self.r.begin(inputs)
        scores = {'alpha':option(0.), 'beta':option(.2)}
        scores['alpha'].update(exploration=.4, score=.4)
        self.r.adjust(scores)
        p = purpose(inputs,'alpha',scores,None,None,None,None,None)
        self.assertEqual(p['pivotal'],['exploration'])
        r = self.r.commit('alpha',scores)
        event = dict(action='alpha', purpose=p,research=r,number=1,input='A · tile 1',
                     votes={'alpha':.4,'beta':.2})
        check_purpose(event,inputs['actions'])
        m = {}
        for i in range(270):
            record(m,event,inputs)
        self.assertEqual(sum(m['purpose']['window'].values()),256)
        self.assertEqual(sum(m['purpose']['counts'].values()),270)
        event['votes']['beta'] = .5
        with self.assertRaises(ValueError):
            check_purpose(event,inputs['actions'])
        p = purpose(inputs,'beta',scores,None,{'probe':'beta'},None,None,None)
        self.assertEqual(p['via'],'probe')
        self.assertEqual(p['pivotal'],[])

    def test_replica_candidates_require_matched_horizon_and_strict_gain(self):
        a = [('s','alpha',.1)]*4
        b = [('s','beta',.2)]*4
        self.assertFalse(discoveries([a,b[:3]]))
        self.assertFalse(discoveries([a,a]))
        self.assertEqual(discoveries([a,b])[0][:2],['s','beta'])
        self.assertFalse(self.r.merge)

    def test_step_clock_does_not_age_with_computation(self):
        worker = Mock(initial={})
        worker.child.poll.return_value = None
        with patch('time.monotonic',return_value=100.) as clock:
            s = resident.Residence(dict(clock='step',active=15.),worker,10)
            s.pace_anchor = 100.
            clock.return_value = 500.
            self.assertEqual(s.active(),15.)
            s.wait(2.)
            self.assertEqual(s.active(),17.)

    def test_step_clock_recovers_brief_overhead_without_jumping_the_simulation(self):
        worker = Mock(initial={})
        worker.child.poll.return_value = None
        with patch('time.monotonic',return_value=100.) as clock:
            s = resident.Residence(dict(clock='step',active=0.),worker,10)
            clock.return_value += .08
            with patch('time.sleep',side_effect=lambda delay: setattr(clock,'return_value',clock.return_value+delay)):
                s.wait(2.)
            self.assertAlmostEqual(clock.return_value,100.2)
            self.assertEqual(s.active(),2.)

    def test_disabled_period_across_restarts_breaks_incomplete_history(self):
        step(self.r)
        self.r.save()
        cold = Student(self.db)
        cold.set_research('off')
        cold.persist()
        active = Student(self.db)
        active.set_research('active')
        r = active.explorer.research
        step(r)
        self.assertEqual(len(r.pending),1)
        self.assertFalse(r.models['experimental'].frames)

    def test_evaluation_sample_is_frozen_before_acting(self):
        world=playground.create()
        farm.install(world,0.)
        world['farm']['observed_only']=True
        body.garden(world,0.,'restricted',0)
        sample1=context_sample(world)
        sample2=copy.deepcopy(sample1)
        world['items'].clear()
        world['farm']['beds']['9']['growth']=3
        self.assertEqual(sample1,sample2)
        self.assertNotIn('loads',sample1)


class Copies(unittest.IsolatedAsyncioTestCase):
    async def test_two_full_students_cannot_change_real_database_or_rng(self):
        db=sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        parent=Student(db,'relational',discover=True,mixture='active')
        parent.set_research('active')
        parent.explorer.senses='active'
        parent.explorer.delayed.mode='active'
        parent.stamp=[100.,100.]
        r=parent.explorer.research
        r.count=48
        r.models['experimental'].frames.extend([
            [sample(), 'alpha', ['one'],sample()],
            [sample(), 'beta', None,sample()]])
        parent.persist()
        image, rng = db.serialize(), parent.engine.decisions.rng.getstate()
        await rehearse(parent)
        self.assertEqual(parent.engine.decisions.rng.getstate(),rng)
        self.assertEqual(db.serialize(),image)
        self.assertEqual(r.central['replicas'],2)
        self.assertEqual(r.central['imagined'],12)
        self.assertFalse(r.models['observer'].memory)
        self.assertFalse(r.merge)
        await rehearse(parent)
        self.assertEqual(r.central['replicas'],2)
        parent.persist()
        loaded = Research(db,'active')
        self.assertEqual(loaded.central['imagined'],12)
        self.assertEqual(len(step(loaded)['rehearsal']),2)
        self.assertIsNone(step(loaded)['rehearsal'])


if __name__ == '__main__':
    unittest.main()
