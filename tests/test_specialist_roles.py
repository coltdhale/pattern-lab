"""Exercise the live roles without requiring a real resident volume."""
import sqlite3
import unittest

from pattern_lab.decision_observer import DecisionObserver
from pattern_lab.expert_associations import Associations
from pattern_lab.live_features import Firing
from pattern_lab.network_view import graph
from pattern_lab.resident_worker import Student


class Roles(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)

    def test_pending_comparison_is_settled_once_and_shadow_cannot_steer(self):
        observer = DecisionObserver(self.db)
        def propose(i, active=True, pending=None):
            return observer.decide(dict(decision=i), 's', 'a', 'b', 'completion', 42, active, pending)
        self.assertEqual(propose(0, False)[::2], ('a', None))
        action, trial, ident = propose(1)
        self.assertEqual(action == 'b', trial['changed'])
        action, entry, continued = propose(2, pending=ident)
        self.assertEqual((action, entry['status'], continued), ('a', 'pending', 1))
        observer.settle(continued, 1.)
        observer.settle(continued, -1.)
        self.assertEqual(observer.summary()['settled'], 1)
        # A joint proposal identifies its largest contributor for display.
        # Only a separate isolated trial can establish that expert's effect.
        self.assertEqual(observer.evidence('s','completion')[2], 1)
        self.assertEqual(observer.evidence('s','isolated/42')[2], 0)
        _, _, isolated = observer.decide(dict(decision=4), 's', 'a','b','completion',42,True,
                                         isolated=True)
        observer.settle(isolated, -1.)
        self.assertEqual(observer.evidence('s','isolated/42')[2], 1)
        self.assertEqual(observer.evidence('s','completion')[2], 1)
        self.assertEqual(observer.evidence('another','completion')[2], 0)
        action, _, ident = observer.decide(dict(decision=3), 's', 'b','b','',None,True)
        self.assertEqual((action,ident),('b',None))

    def test_only_real_results_teach_whether_to_follow_advice(self):
        observer = DecisionObserver(self.db)
        for i in range(1, 121):
            for scope,sign in [('first',1),('second',-1)]:
                action, row, ident = observer.decide(dict(decision=2*i+(sign==1)),scope,
                    'base','proposal','simulation',None,True)
                self.assertTrue(0 < row['probability'] < 1)
                observer.settle(ident, sign if action=='proposal' else -sign)
        self.assertAlmostEqual(observer.evidence('first','simulation')[0], 2.)
        self.assertAlmostEqual(observer.evidence('second','simulation')[0], -2.)
        self.assertEqual(observer.summary()['settled'], 240)
        self.assertLess(row['probability'], .5)

    def test_future_firings_learn_online_and_can_drive_a_child(self):
        student = Student(self.db,mixture='active')
        pool = student.engine.pathways.experts
        learner = pool.challenger
        previous = None
        for i in range(1,101):
            # Alternation has no action label or reward.
            working = dict(selected=[Firing('symbol/'+str(i%2),'symbol')],
                           nodes=[],resources=dict(memory=16))
            history, cues = learner.observe(working, previous, 's')
            history, issued = learner.issue(dict(decision=i),'read',history,cues,16)
            previous = dict(scope='s',signals=history)
            pool.dream()
        self.assertGreater(learner.summary()['useful'],0)
        parent = next(f for f in issued if f['used'] and f['lag']==1)
        self.assertIn('question',pool.explain(parent['id']))
        before = self.db.execute('SELECT sum(n) FROM signal_models').fetchone()
        for _ in range(4):
            pool.dream()
        self.assertEqual(before,self.db.execute('SELECT sum(n) FROM signal_models').fetchone())
        self.assertEqual(learner.observe(working,previous,'other')[0],[])
        history, cues = learner.observe(working,previous,'s')
        cue = 'expert/'+str(parent['id'])
        self.assertEqual(cues[cue],parent['p'])
        child = pool.create('signal','look',[cue,'question/child'],[parent['key']],cue)
        self.db.execute("INSERT INTO signal_models(expert,action,cue,target,lag) VALUES(?,'look',?,'raw',2)",
                        (child,cue))
        _, asked = learner.issue(dict(decision=101),'look',history,cues,16)
        self.assertEqual((asked[0]['parent'],asked[0]['x']), (parent['id'],parent['p']))
        network = graph(student.engine,compact=True)
        node = network['nodes']['expert/'+str(child)]
        self.assertEqual(node['parents'],[cue])
        self.assertEqual(node['agent'][16:18], ['raw',2])
        pool.enable(parent['id'], False)
        _, cues = learner.observe(working,dict(scope='s',signals=[]),'s')
        self.assertNotIn(cue, cues)
        self.assertFalse(learner.issue(dict(decision=102),'look',[],cues,16)[1])

    def test_integer_association_keys_survive_migration_and_reopening(self):
        self.db.executescript("""
            CREATE TABLE specialist_exposure(feature TEXT PRIMARY KEY,n INTEGER);
            CREATE TABLE specialist_links(source TEXT,target TEXT,n INTEGER,PRIMARY KEY(source,target));
            CREATE INDEX specialist_neighbors ON specialist_links(source,n DESC);
            INSERT INTO specialist_exposure VALUES('',20),('one',3),('two',3);
            INSERT INTO specialist_links VALUES('one','two',3),('two','one',3);
        """)
        for _ in range(2):
            a = Associations(self.db)
            self.assertEqual(a.recall(['one'],2),['two'])
            self.assertEqual(self.db.execute('SELECT typeof(source),sum(n) FROM specialist_links').fetchone(),
                             ('integer',6))
