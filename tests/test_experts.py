"""Online forecasting, credit boundaries and the read-only agent projection."""
from contextlib import closing
import json
import sqlite3
import sys
import unittest

from pattern_lab.associations import Associations
from pattern_lab.live import LiveEngine
from pattern_lab.live_pathways import LivePathways
from pattern_lab.investigation import Imagination
from pattern_lab.network_view import graph
from pattern_lab.resident_worker import Student


class Specialists(unittest.TestCase):
    def pool(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        return LivePathways(db, mixture='active').experts

    @staticmethod
    def frame(i, terms=('word/a',)):
        return dict(decision=i, terms=list(terms), observer={}, budget=16)

    def settle(self, pool, i, target, context='here', terms=('word/a',)):
        frame = self.frame(i, terms)
        issued = pool.advise(frame, context, 'immediate', 'go', 0.)
        pool.settle(pool.choose(frame, dict(immediate=issued)), context, 'immediate', 'go', target)
        return issued

    def test_discovery_proposes_but_cannot_earn_real_credit(self):
        p = self.pool()
        for i in range(12):
            self.settle(p, i+1, 1 if i%2 else -1, terms=['word/a' if i%2 else 'word/b'])
        for _ in range(14):
            p.dream()
        stats = p.status()
        self.assertEqual(stats['total'], 2)
        self.assertEqual(stats['evaluated'], 0)
        self.assertEqual(stats['waiting'], 0)
        self.assertEqual(stats['outcomes']['immediate']['rated'], 12)
        self.assertEqual(self.settle(p, 14, 1.)['value'], 0.)
        self.assertGreater(self.settle(p, 15, 1.)['offers'][0]['weight'], 0.)
        self.assertGreater(self.settle(p, 16, 1.)['value'], 0.)
        self.assertEqual(self.settle(p, 17, -1., context='elsewhere')['value'], 0.)
        self.assertEqual(self.settle(p, 18, -1., terms=['word/c'])['offers'], [])

    def test_offload_preserves_evidence_and_a_reversal_can_silence_an_expert(self):
        p = self.pool()
        ident = p.create('immediate','go',['word/a'],[],'word/a',seed=1.)
        for i in range(10):
            self.settle(p, i, 1.)
        before = p.describe(ident)
        p.enable(ident, False)
        self.assertEqual(self.settle(p, 11, -1.)['offers'], [])
        p.enable(ident, True)
        self.assertEqual(p.describe(ident)['current'], before['current'])
        self.assertGreater(self.settle(p, 12, -1.)['value'], 0.)
        self.assertEqual(self.settle(p, 13, -1.)['value'], 0.)

    def test_dependency_transfer_relabels_locally_and_never_imports_trust(self):
        teacher, student = self.pool(), self.pool()
        parent = teacher.create('immediate','go',['word/a'],[],'word/a',seed=1.)
        key = teacher.describe(parent)['key']
        child = teacher.create('completion','stop',['prior/'+key,'word/b'],[key],'word/b',seed=.75)
        for i in range(6):
            self.settle(teacher, i, 1.)
        packet = teacher.pack(child,method='skill')
        student.create('immediate','other',['word/other'],[],'word/other')
        outcome = student.attach(packet, 'first')
        self.assertEqual(outcome['ids'], [2,3])
        self.assertEqual(student.describe(3)['depth'], 2)
        self.assertEqual(student.attach(packet, 'second'), outcome)
        self.assertEqual(student.status()['evaluated'], 0)
        issued = self.settle(student, 9, 1.)
        self.assertEqual(issued['value'], 0.)
        self.assertEqual(len(issued['offers'][0]['sources']), 1)
        self.assertEqual(len(student.explain(2)['sources']), 2)
        self.assertEqual(student.describe(2)['current']['count'], 1)
        with self.assertRaises(ValueError):
            student.attach(dict(packet,records=list(reversed(packet['records']))))
        with self.assertRaises(ValueError):
            student.attach(dict(packet,records=[dict(packet['records'][0],command='unsafe')]))
        with self.assertRaises(ValueError):
            student.attach(dict(packet,records=[dict(packet['records'][0],forecast=float('nan'))]))

    def test_lesson_only_excludes_near_miss_and_local_prototype(self):
        teacher, student = self.pool(), self.pool()
        frames = [dict(decision=i, observed=terms, outcome=y, before=0.,after=0.)
                  for i,terms,y in [(1,['word/a'],1.),(2,[],-1.)]]
        ident = teacher.create('immediate','go',['word/a'],[],'word/a',seed=-1.,examples=frames)
        packet = teacher.pack(ident,method='lesson')
        self.assertNotIn('forecast', packet['records'][0])
        student.attach(packet)
        self.assertEqual(student.model(1)['mean'], 1.)
        self.assertEqual(student.model(1)['count'], 0)
        local = teacher.create('immediate','go',['sense/vision:4'],[],'sense/vision:4',seed=1.)
        self.assertFalse(teacher.pack(local)['records'])

    def test_information_can_change_a_choice_or_be_worth_zero(self):
        p = self.pool()
        db = p.db
        for i in (1,2,3):
            db.execute('INSERT INTO belief_states VALUES (?,?,?,?,?,?,1,1)',
                       (i,'s',str(i),str(i),'["word/a"]','["go","wait"]'))
        for i, y in ((2,1.),(3,-1.)):
            db.execute('INSERT INTO belief_edges VALUES (1,?,?,9,0.,0)', ('inspect',i))
            for action, result in (('go', y),('wait',-y)):
                p.beliefs.rate(dict(state=i),i,action,result,False,'s')
        p.create('immediate','go',['word/a'],[],'word/a',seed=.5)
        state = dict(posterior={'1':1.}, duration=None, context='x')
        allocation = p.effort.allocate('s', dict(planning=64))
        count = db.total_changes
        imagined = Imagination(p, state, 's', allocation, .9).evaluate(['inspect'],{'inspect':0.})['inspect']
        self.assertAlmostEqual(imagined['information'],18/19)
        self.assertAlmostEqual(imagined['future'],.9*18/19)
        self.assertAlmostEqual(sum(imagined['probabilities'].values()) + imagined['terminal'], 1.)
        self.assertEqual(db.total_changes, count, 'imagination cannot write to real memory')
        # Use real observations to update the belief and invalidate its lookup cache.
        for i in (4, 5):
            p.beliefs.rate(dict(state=3), i, 'go', 1., False, 's')
            p.beliefs.rate(dict(state=3), i, 'wait', -1., False, 's')
        same = Imagination(p, state, 's', allocation, .9).evaluate(['inspect'],{'inspect':0.})['inspect']
        self.assertEqual(same['information'], 0.)

    def test_late_return_uses_only_linked_steps_and_is_settled_once(self):
        p = self.pool()
        r = p.returns
        prediction = dict(horizon=2,simple=0.,simulated=1.,work=1)
        for i, previous in [(1,None),(2,None),(3,1)]:
            r.issue(i, previous,'s',prediction,{},.5)
        r.observe(3, 1., True)
        r.observe(2, -1., False)
        self.assertEqual(r.summary()['scored'], 1)
        r.observe(1, .5, False)
        r.observe(1, .5, False)
        self.assertEqual(r.summary()['scored'], 2)
        self.assertEqual(p.db.execute('SELECT target FROM specialist_forecast_results WHERE decision=1').fetchone()[0],1.)

    def test_specialists_and_real_inputs_share_graph_ids(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        student = Student(db, mixture='active')
        p = student.engine.pathways.experts
        parent = p.create('immediate','go',['symbol/a'],[],'symbol/a')
        key = p.describe(parent)['key']
        p.create('completion','stop',['prior/'+key,'word/b'],[key],'word/b')
        network = graph(student.engine)
        self.assertEqual(network['counts']['Specialist'], 2)
        self.assertEqual(network['nodes']['expert/2']['parents'], ['expert/1','word/b'])
        self.assertEqual(network['nodes']['expert/2']['agent']['depth'], 2)
        self.assertEqual(network['nodes']['expert/1']['parents'], ['symbol/a'])
        self.assertEqual(network['total'],sum(network['counts'].values()))

    @unittest.skipUnless(sys.platform == 'linux', 'Linux supervisor')
    def test_confined_worker_teaching_restart_and_graph(self):
        from pattern_lab.resident import Worker, check_decision
        p = self.pool()
        ident = p.create('immediate','go',['symbol/a'],[],'symbol/a',seed=1.)
        with closing(Worker(None, mixture='active')) as worker:
            received = worker.call('learn',packet=p.pack(ident))
            self.assertEqual(received['ids'], [1])
            for i in range(4):
                item = dict(actions=['go'],symbols=['a'],stream='lab')
                result = worker.call('observe', input=item, stamp=[i,i])
                self.assertEqual(check_decision(result,item['actions']), 'go')
                self.assertEqual(result['mixture']['immediate']['votes'][0][0],1)
                worker.call('rate',result=[1.,True,True])
            saved = worker.call('save')
        with closing(Worker(saved,mixture='active')) as restored:
            self.assertEqual(restored.call('explain',ident=1)['current']['count'],4)
            self.assertEqual(restored.call('graph')['nodes']['expert/1']['agent']['trials'],4)


class LiveSpecialists(unittest.IsolatedAsyncioTestCase):
    async def run_stream(self, mode):
        events = []
        async def publish(message):
            events.append(message)
        with closing(sqlite3.connect(':memory:')) as db:
            engine = LiveEngine(db, Associations(db), publish, mixture=mode,
                                allow_external=False, background_credit=False)
            await engine.start()
            results = []
            try:
                for i in range(24):
                    observation = await engine.submit(stream='lab',symbols=[str(i%2)],actions=['a','b'],
                                                      reset_context=i%4==0)
                    await engine.queue.join()
                    result = next(e for e in reversed(events) if e['type']=='live_decision')
                    self.assertEqual(result['decision_id'],observation['id'])
                    results.append(result['action'])
                    if mode != 'off':
                        self.assertAlmostEqual(sum(result['belief']['posterior'].values()),1.)
                    feedback = dict(terminal=i%4==3, success=True if i%4==3 else None)
                    for _ in range(2):
                        await engine.feedback('lab',observation['id'],float(2*(i%2)-1),**feedback)
                    if mode != 'off':
                        engine.pathways.experts.dream()
                if mode != 'off':
                    stats = engine.pathways.experts.status()
                    self.assertEqual(stats['outcomes']['immediate']['rated'], 24)
                    self.assertEqual(stats['outcomes']['completion']['rated'], 24)
            finally:
                await engine.stop()
        return results

    async def test_shadow_leaves_policy_alone_and_retries_are_idempotent(self):
        self.assertEqual(await self.run_stream('off'),await self.run_stream('shadow'))
        await self.run_stream('active')
