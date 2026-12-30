"""Sensor conditions and voluntary alternative routes on anonymous transitions."""
import json
import random
import sqlite3
import unittest
from unittest.mock import patch

from pattern_lab import body, farm
from pattern_lab.episodic import EpisodicMemory
from pattern_lab.live_intentions import witnessed
from pattern_lab.playground import Playground, create
from pattern_lab.prerequisites import Prerequisites
from pattern_lab.sensorimotor import Sensorimotor, Step, contrast, present


def transition(i, action='try', reading=.1, next_reading=None, *, mark='x', hit=False):
    if next_reading is None:
        next_reading = reading
    fields = dict(view=mark, slot='_')
    after = dict(fields, slot=mark if hit else '_')
    values = (0., 0., reading)
    controls = frozenset((action, 'watch'))
    return Step(i, i+1, action, values, (0., 0., next_reading), fields, after, controls, controls)


class Sensing(unittest.TestCase):
    def test_readings_before_choice_without_hidden_load_or_cause(self):
        state = create()
        farm.install(state, 0)
        state['farm'].update(observed_only=True, food=1)
        body.garden(state, 0, 'restricted', 0)
        physical = state['body']
        state['items']['rope'] = state['tile']
        physical['energy'] = physical['loads']['rope'] + .1
        sim = Playground(state)
        snapshot = sim.observation()
        self.assertEqual(snapshot['sensors'][3:], [physical['energy'], 0., 0.])
        self.assertEqual(sim.observation(extended=False)['sensors'], snapshot['sensors'][:4])
        control = json.loads(json.dumps(state))
        control['body']['restricted'] = False
        control['body']['loads']['rope'] = 0.
        self.assertEqual(Playground(control).observation(), snapshot)
        sim.act('consume')
        self.assertEqual(sim.observation()['sensors'][4], .25)
        self.assertIsNone(sim.act('take'))
        sim.advance(1)
        self.assertGreater(sim.observation()['sensors'][5], 0.)
        self.assertEqual(snapshot['sensors'][4:], [0., 0.])
        self.assertEqual(Playground(json.loads(json.dumps(state))).observation(), sim.observation())
        sim.act('wait')
        self.assertEqual(sim.observation()['sensors'][5], 0.)

    def test_ignored_and_missing_readings_cannot_supply_a_condition(self):
        known = [transition(i, reading=(i%2), hit=True) for i in range(80)]
        self.assertIsNone(contrast([(s, True) for s in known], numeric=True))
        self.assertIsNone(present(('sensor',3,.5,True), [0.], {}, ()))
        self.assertIsNone(present(('field','missing','a',False), [], {}, ()))
        self.assertIsNone(witnessed(['direction', 1, .1, True], dict(sensors=[.5])))
        self.assertFalse(witnessed(['direction', 0, .1, False], dict(sensors=[.1])))
        self.assertTrue(witnessed(['field','key','v',False], dict(symbols=['key/u'])))

    def test_held_out_contradiction_rejects_a_training_split(self):
        examples = []
        for i in range(100):
            bit = i%2
            check = i*2654435761 % 2**32 < 2**30
            examples.append((transition(i, reading=bit), bool(bit) != check))
        self.assertIsNone(contrast(examples, numeric=True))

    def test_recent_evidence_can_retire_and_reverse_an_old_condition(self):
        samples = [(transition(i, reading=i%2), bool(i%2)) for i in range(512)]
        self.assertTrue(contrast(samples, numeric=True).test[-1])
        for i in range(512, 576):
            samples.append((transition(i, reading=i%2), not bool(i%2)))
            if i == 543:
                self.assertIsNone(contrast(samples, numeric=True))
        model = contrast(samples, numeric=True)
        self.assertFalse(model.test[-1])
        self.assertEqual(model.support, 64)

    def test_shuffled_readings_seldom_pass_the_evidence_check(self):
        admitted = 0
        for seed in range(50):
            rng = random.Random(seed)
            samples = []
            for t in range(64):
                step = transition(t)
                step.before = tuple(rng.random() for _ in range(6))
                samples.append((step, rng.random()>.5))
            admitted += contrast(samples, numeric=True) is not None
        self.assertLessEqual(admitted, 2)

    def test_a_condition_cannot_turn_the_requested_result_into_its_own_source(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        planner = Prerequisites(db)
        planner.senses = 'active'
        planner.totals['playground', 'try'] = 200
        for i in range(200):
            name = str(i % 5)
            hit = i % 10 < 6
            sample = transition(i, mark=name, reading=float(hit), hit=hit)
            # The desired mark is recorded on only some visits. It strongly
            # agrees with the result there but explains far fewer examples.
            if i % 3 == 0:
                sample.fields['goal'] = name
            if hit:
                for role in ('goal','view'):
                    if role in sample.fields:
                        key = 'playground', 'try', role, 'slot'
                        planner.copies[key] += 1
                        planner.examples[key].add(name)
            planner.physical.record(sample)
        self.assertGreater(planner.physical.transfer('try', 'goal', 'slot').likely, .9)
        result = planner.transfer('playground', 'slot', True, 'goal')
        self.assertEqual(result, (.6, 'try', 'view'))

    def test_discovers_opposite_direction_and_can_revive_under_new_readings(self):
        memory = Sensorimotor()
        for i in range(100):
            memory.record(transition(i, reading=i%2, hit=i%2==0))
        split = memory.transfer('try', 'view', 'slot')
        self.assertEqual(split.test[1], 2)
        self.assertFalse(split.test[-1])
        self.assertTrue(present(split.test, [0,0,0], {}, ()))
        self.assertGreater(split.gain, 0.)
        self.assertLess(split.unlikely, .05)

    def test_free_experiment_seeks_missing_evidence_in_either_direction(self):
        # Success always occurs on the higher side. Which side is worth
        # testing depends entirely on what was observed less frequently.
        for rare in (False, True):
            memory = Sensorimotor()
            for i in range(120):
                high = (i % 4 == 0) == rare
                memory.record(transition(i, reading=float(high), hit=high))
            item = dict(sensors=[0.,0.,float(rare)], actions=['try', 'watch'])
            def ask(frame):
                return memory.question(frame, {'view':'X','slot':'_'}, 'try', 'view', 'slot', lambda _: None)
            proposal = ask(item)
            self.assertEqual(proposal['first'], 'try')
            self.assertEqual(proposal['experiment']['high'], rare)
            self.assertEqual(proposal['trials'], 30)
            self.assertIsNone(ask(dict(item, actions=['watch'])))
            self.assertIsNone(ask(dict(item, goal='assigned')))
            self.assertIsNone(ask(dict(item, reset_context=True)))
            self.assertEqual(memory.revision, 120)

    def test_older_episodes_restore_a_condition_without_double_counting(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.execute('CREATE TABLE live_decisions(id INTEGER PRIMARY KEY,stream,scope,action,success,terminal)')
        episodes = EpisodicMemory(db)
        def record(i, high, hit):
            name = str(i%4)
            frame = dict(stream='playground', sensors=[0.,0.,float(high)],
                         symbols=['view/'+name, 'slot/_'], actions=['try','watch'])
            step = 2*i+1
            episodes.record(step, frame, step)
            episodes.record(step+1, dict(frame, symbols=['view/_','slot/'+name]) if hit else frame, step+1)
            episodes.link(step,'try',step+1)
        for i in range(160):
            record(i, i < 80 and i%2, i < 80 and i%2)
        def planner():
            with patch.object(Sensorimotor, 'capacity', 64):
                result = Prerequisites(db)
            result.senses = 'active'
            result.physical.capacity = 64
            result.update()
            return result
        resolver = planner()
        def learned():
            return resolver.physical.transfer('try','view','slot')
        self.assertTrue(learned().test[-1])
        self.assertEqual(learned().support, 160)
        resolver.update()
        self.assertEqual(learned().support, 160)
        for i in range(160,192):
            record(i, False, False)
        resolver.update()
        self.assertEqual(learned().support, 192)
        self.assertEqual(learned(), planner().physical.transfer('try','view','slot'))
        for i in range(192,256):
            record(i, i%2, not i%2)
        resolver.update()
        self.assertFalse(learned().test[-1])

    def test_supported_dependency_chain_without_named_controls_or_replay_credit(self):
        memory = Sensorimotor()
        for i in range(80):
            hit = i%2==0
            j = i*6
            memory.record(transition(j,'try', int(hit), hit=hit))
            memory.record(transition(j+1,'watch'))
            on = i%3==0
            memory.record(transition(j+2,'toggle', next_reading=.7 if on else .1,
                                     mark='bright' if on else 'dark'))
            memory.record(transition(j+3,'watch', .7 if on else .1))
            step = transition(j+4, 'prime', mark='dark')
            step.result['view'] = 'bright'
            memory.record(step)
            memory.record(transition(j+5, 'watch', mark='dark'))
        split = memory.transfer('try', 'view', 'slot')
        self.assertGreater(split.likely, .9)
        item = dict(sensors=[0.,0.,.1], actions=['watch','try','toggle','prime'])
        plan = dict(value=.7, actions=['try'])
        memory.assess(item, {'view':'dark'}, plan, split, 'try', lambda _: None)
        self.assertEqual(plan['actions'], ['prime'])
        self.assertEqual(plan['stage'], 'investigate')
        self.assertTrue(witnessed(plan['condition'], dict(symbols=['view/bright'])))
        memory.assess(item, {'view':'bright'}, plan, split, 'try', lambda _: None)
        self.assertEqual(plan['actions'], ['toggle'])
        self.assertTrue(witnessed(plan['condition'], dict(sensors=[0,0,.2])))
        # An onset cannot be credited for sustaining an earlier change.
        ongoing = dict(value=.7, actions=['try'])
        memory.assess(dict(item, sensors=[0,0,.2]), {'view':'bright'}, ongoing,
                      split, 'try', lambda _: None)
        self.assertEqual(ongoing['actions'], ['try'])
        self.assertTrue(ongoing['sensation']['advancing'])
        self.assertEqual(memory.revision, 480)

    def test_real_role_binding_survives_failed_attempts_and_reload(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.execute('CREATE TABLE live_decisions(id INTEGER PRIMARY KEY,stream,scope,action,success,terminal)')
        memory = EpisodicMemory(db)
        rng = random.Random(18)
        def point(mark, slot, x):
            return dict(stream='playground', actions=['combine','watch'], sensors=[0.,0.,x],
                        goal='trial', symbols=['view/'+mark,'slot/'+slot,'ask/'+mark])
        for i in range(120):
            t = 2*i+1
            mark = str(i%4)
            x = float(rng.random() > .75)
            memory.record(t, point(mark, '_', x), t)
            after = point(mark, mark if x else '_', x)
            if x:
                # The copied value is no longer present in the source.
                after['symbols'][0] = 'view/_'
            memory.record(t+1, after, t+1)
            memory.link(t,'combine',t+1)
            if x:
                db.execute('INSERT INTO live_decisions VALUES (?,?,?,?,1,1)',
                           (t+1,'playground',json.dumps(['trial','actions']),'share'))
        planner = Prerequisites(db)
        planner.senses = 'active'
        good = planner.predict(point('new','_',1.), 244)
        bad = planner.predict(point('new','_',0.), 244)
        self.assertGreater(good['value'], .8)
        self.assertLess(bad['value'], .1)
        self.assertEqual(good['actions'], ['combine'])
        self.assertEqual(good['sensation']['trials'], 120)
        db.commit()
        restored = sqlite3.connect(':memory:')
        self.addCleanup(restored.close)
        db.backup(restored)
        clone = Prerequisites(restored)
        clone.senses = 'active'
        self.assertEqual(clone.predict(point('new','_',1.), 244), good)
        clone.senses = 'shadow'
        self.assertIsNone(clone.predict(point('new','_',1.), 244))

        # The needed object is at a different site. Leaving it must not
        # erase the evidence of an obstruction or require a local operation.
        away = dict(point('other','_',0.), sensors=[1.,0.,0.], actions=['return','watch'],
                    symbols=['view/other','slot/_','ask/new'])
        memory.record(245, away, 245)
        memory.record(246, point('new','_',0.), 246)
        memory.link(245, 'return', 246)
        route = planner.predict(away, 247)
        self.assertEqual(route['stage'], 'recall')
        self.assertLess(route['value'], .1)
        self.assertEqual(route['sensation']['operation'], 'combine')
        self.assertNotIn('combine', away['actions'])
        self.assertEqual(route['actions'], ['return'])
        self.assertGreater(planner.predict(dict(away, sensors=[1.,0.,1.]), 248)['value'], .8)
