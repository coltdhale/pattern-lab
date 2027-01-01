"""Seven development stages. All fixtures are private, disposable worlds."""
import json
import random
import sqlite3
import unittest

from pattern_lab import village
from pattern_lab.body_planning import Investigations, simulation
from pattern_lab.capabilities import Capabilities, CHANNELS, outcomes, readings
from pattern_lab.consequences import events, encounter, quantize
from pattern_lab.embodiment import BodyMemory
from pattern_lab.temporal_forecasts import HORIZONS, TemporalForecasts
from pattern_lab.forecast_search import predict, grade
from pattern_lab.resident import check_decision
from pattern_lab.resident_worker import Student


def sensors(level, distractor=0., channel=41):
    values = [0.]*45
    values[channel] = level
    values[13] = distractor
    return values


def seed(model, motor='m2', source='m5', channel=41):
    # No labels or values of interest are supplied to the learner in advance.
    for i in range(6):
        x = sensors(.1*i, i%2, channel)
        y = sensors(.1*(i+1), 1-i%2, channel)
        model.begin(x, [source,motor,'m6'], False)
        model.confirm(source,y,None,-.1)
        model.begin(x, [source,motor,'m6'], False)
        model.confirm('m6',x,None,-.1)
    for i,v in enumerate([.4,.5,.42,.45,.1,.2,.3,.25]):
        z = sensors(v,i%2,channel)
        model.begin(z,[source,motor,'m6'],False)
        model.confirm(motor,z,['click'] if v>=.4 else None,-.1)
    return model


class ExperienceTests(unittest.TestCase):
    def test_1_float_boundary_and_simultaneous_effects(self):
        before = dict(protocol=3,grounded=False,contact=False,organs=[0.]*6)
        after = dict(before,grounded=True,contact=True,organs=[0.]*5+[1.])
        a,b = [village.physical_effect(before,dict(after,flow=[0,0,v/180]))
               for v in (-27.00003058,-26.99993938)]
        self.assertEqual(a,b)
        self.assertEqual(events(a),[['contact'],['motion',0,0,-2],['ground',True],['touch',8]])
        self.assertNotEqual(a,village.physical_effect(before,dict(after,flow=[0,0,-20/180])))
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.execute('CREATE TABLE play_effects(effect PRIMARY KEY, encounters INTEGER)')
        for event in events(a):
            self.assertEqual(encounter(db,event),(1,.9))
        self.assertEqual(encounter(db,a),(2,.60711))
        self.assertEqual(encounter(db,None),(0,-.1))
        samples = [1.48,1.485,1.49,1.50,1.51]
        self.assertEqual(quantize(1.501,samples),1)
        self.assertEqual(quantize(2.8,samples),3)

    def test_2_equivalent_states_generalize_then_split(self):
        model = seed(Investigations({})).model
        low = model.state(readings(sensors(.1)))
        self.assertTrue(low)
        self.assertEqual(low,model.state(readings(sensors(.21,.99))))
        self.assertNotEqual(low,model.state(readings(sensors(.42,.99))))
        self.assertEqual(len(model.cases['m2']),8)
        # Later contradictory examples retire the previous distinction.
        for i in range(128):
            x = readings(sensors((i%5)/10))
            model.observe('m2',x,x,[],0.)
        self.assertFalse(model.rules['m2'])
        self.assertEqual(len(model.cases['m2']),128)

    def test_3_learn_prerequisite_under_remapped_controls_and_channels(self):
        for a,b,j in [('m2','m5',3),('m7','m1',42),('m8','m0',34)]:
            system = seed(Investigations({}),a,b,j)
            token = outcomes(['click'])[0]
            rule = system.model.rules[a][token]
            self.assertEqual(CHANNELS[rule['channel']],j)
            system.begin(sensors(0.,channel=j),[a,b,'m6'],False)
            self.assertEqual(system.best,[b]*4+[a])
            self.assertNotIn('m6',system.paths)
            self.assertEqual(system.horizon,8)

    def test_4_objective_survives_checkpoint_and_replans_after_a_pause(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        body = BodyMemory(db)
        system = seed(body.investigations)
        system.begin(sensors(0.),['m2','m5','m6'],False)
        self.assertEqual(system.confirm('m5',sensors(.1),None,-.1)['status'],'pursuing')
        body.save(db)
        reopened = BodyMemory(db).investigations
        reopened.begin(sensors(.1),['m2','m6'],False)
        self.assertEqual(reopened.confirm('m6',sensors(.1),None,-.1)['status'],'suspended')
        reopened.begin(sensors(.3),['m2','m5','m6'],False)
        self.assertEqual(reopened.best,['m5','m2'])
        reopened.confirm('m5',sensors(.4),None,-.1)
        reopened.begin(sensors(.4),['m2','m5','m6'],False)
        self.assertEqual(reopened.confirm('m2',sensors(.4),['click'],-.1)['status'],'resolved')
        self.assertEqual(reopened.data['resolved'],1)
        self.assertEqual(list(reopened.skills.values()),[['m5','m2']])
        reopened.begin(sensors(.1),['m2','m5'],False)
        reopened.confirm('m2',sensors(.1),None,-.1)
        reopened.begin(sensors(.1),['m2','m5'],True)
        self.assertFalse(reopened.data['questions'])
        self.assertEqual(reopened.data['resolved'],1)

    def test_5_experiment_changes_the_rank_but_central_can_decline(self):
        system = seed(Investigations({}))
        system.begin(sensors(0.),['m2','m5','m6'],False)
        self.assertGreater(system.allowance('m5',{}),system.allowance('m6',{}))
        self.assertGreater(system.allowance('m5',{}),system.allowance('m2',{}))
        self.assertLess(system.model.inquiry('m6',system.x),system.model.inquiry('m4',system.x))
        from pattern_lab.central import Central, initial
        policy = Central(initial())
        policy.begin('here',False)
        policy.investigations = system
        policy.d['quality']['test'] = dict(gain=1.,recent=1.,cross=5.,square=1.)
        policy.offer('m6','test',1.)
        policy.offer('m5','test',-1.)
        ranked = policy.rank(['m5','m6'])
        self.assertGreater(ranked['m6']['score'],ranked['m5']['score'])

    def test_6_counterfactual_chain_and_shortcut_leave_evidence_unchanged(self):
        model = Capabilities({})
        for _ in range(4):
            for x in ([0.,0.],[1.,0.],[1.,1.],[0.,1.]):
                model.observe('a',x,[1.,x[1]],[],0.)
                model.observe('b',x,[x[0],x[0]],['open'] if x[0] else [],0.)
                model.observe('c',x,x,['click'] if x[1] else [],0.)
        before = json.dumps(model.data)
        paths = simulation(model,'abc',[0.,0.],'c','click')
        self.assertEqual(paths['a'],['a','b','c'])
        self.assertEqual(json.dumps(model.data),before)
        self.assertFalse(simulation(model,'ac',[0.,0.],'c','click',paths['a']))
        self.assertEqual(simulation(model,'abc',[0.,1.],'c','click'),{'c':['c']})

    def test_7_equation_search_uses_future_labels_and_keeps_roles_separate(self):
        bank = {}
        for _ in range(10):
            for a,b in ((0.,1.),(1.,0.),(0.,0.),(1.,1.)):
                saved = predict(bank,'effect',[a,b])
                grade(bank,saved,abs(a-b))
                grade(bank,predict(bank,'recall',[a,b]),a*b)
        prediction = predict(bank,'effect',[1.,1.])
        self.assertEqual(prediction['winner'],'gap(x0,x1)')
        self.assertEqual(prediction['estimate'],0.)
        self.assertEqual(predict(bank,'recall',[1.,1.])['estimate'],1.)
        self.assertEqual(predict(bank,'sequence',[1.,0.])['winner'],'x0')
        prior = json.dumps(bank)
        for _ in range(10):
            predict(bank,'effect',[0.,0.])
        self.assertEqual(prior,json.dumps(bank))


    def test_credit_windows_mature_only_on_contiguous_receipts(self):
        t = TemporalForecasts({}, {}, .9)
        for i in range(31):
            t.begin('f',['a','b'],False)
            t.confirm('a' if i%2 else 'b',(-1)**i)
        self.assertNotIn('credit/32', t.history)
        t.begin('f',['a','b'],True)
        t.confirm('b',.5)
        self.assertEqual(len(t.pending),1)
        for i in range(31):
            t.begin('f',['a','b'],False)
            t.confirm('a',0)
        self.assertEqual(len(t.history['credit/32']),1)
        self.assertAlmostEqual(t.history['credit/32'][0][2],(1+.5/sum(t.weights))/2)
        self.assertNotIn('credit/32',t.stats)
        for h in HORIZONS:
            t.stats['credit/'+str(h)] = [100,1.,.01,.001]
        t.stats['credit/16'] = [100,1.,.5,.01]
        t.begin('f',['a','b'],False)
        self.assertEqual(t.best,16)
        t.stats['credit/16'][-1] = -.001
        t.begin('f',['a','b'],False)
        self.assertNotEqual(t.best,16)


class Integration(unittest.IsolatedAsyncioTestCase):
    async def test_cold_student_discovers_sequence_without_demonstrations(self):
        # The world alone knows which anonymous control changes the reading
        # and which can produce an effect only after four increments.
        for run in (7,8,9,12,15):
            with self.subTest(run=run):
                db = sqlite3.connect(':memory:')
                student = Student(db,'relational',discover=True,mixture='active')
                student.set_research('active')
                student.body_mode = 'active'
                student.explorer.senses = student.explorer.delayed.mode = 'active'
                student.engine.decisions.rng.seed(run)
                rng = random.Random(run)
                menu = ['m2','m5','m6']
                increment, trigger, _ = rng.sample(menu,3)
                channel = rng.choice([3,34,39,41])
                x = 0
                def read():
                    v = sensors(x/10,channel=channel)
                    v[14] = rng.random()
                    return v
                y = read()
                await student.engine.start()
                try:
                    for tick in range(100):
                        item = dict(stream='playground',symbols=['body/v3'],sensors=y,actions=menu)
                        result = await student.decide(item,[tick,tick])
                        action = check_decision(result,menu,y)
                        effect = None
                        if action==increment:
                            x = min(10,x+1)
                        if action==trigger and x>=4:
                            effect = ['click']
                            x = 0
                        y = read()
                        feedback = await student.experience(effect,after=y)
                        village.check_agency(feedback['agency'],action)
                        if feedback['agency']['inquiry']['status']=='resolved':
                            break
                    self.assertIn([increment]*4+[trigger],student.body.investigations.skills.values())
                finally:
                    await student.engine.stop()
                    db.close()

    async def test_student_carries_the_experiment_across_real_receipts(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        student = Student(db,'relational',discover=True,mixture='active')
        student.set_research('active')
        student.body_mode = 'active'
        student.explorer.senses = student.explorer.delayed.mode = 'active'
        student.engine.decisions.rng.seed(7)
        student.body = BodyMemory(db)
        seed(student.body.investigations)
        student.body.d['mode'] = 'active'
        await student.engine.start()
        try:
            x,seen = 0.,[]
            for tick in range(5):
                item = dict(stream='playground',symbols=['body/v3'],sensors=sensors(x),
                            actions=['m2','m5','m6'])
                result = await student.decide(item,(tick,tick))
                action = check_decision(result,item['actions'],item['sensors'])
                seen.append(action)
                if action=='m5':
                    x = min(1.,x+.1)
                effect = ['click'] if action=='m2' and x>=.4 else None
                reply = await student.experience(effect,after=sensors(x))
                village.check_agency(reply['agency'],action)
            self.assertEqual(seen,['m5']*4+['m2'])
            self.assertEqual(reply['agency']['inquiry']['status'],'resolved')
            self.assertEqual(student.body.central.d['count'],5)
            self.assertEqual(student.body.central.d['graded'],2)
        finally:
            await student.engine.stop()
