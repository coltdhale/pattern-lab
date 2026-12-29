"""Regression cases for delayed outcomes, memory boundaries and simulation."""
import json
import random
import sqlite3
from unittest import IsolatedAsyncioTestCase

from pattern_lab.associations import Associations
from pattern_lab.live import LiveEngine


class LiveDecisionTests(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.events = []
        self.engine = LiveEngine(self.db, Associations(self.db), self.publish)
        await self.engine.start()
        self.addAsyncCleanup(self.engine.stop)

    async def publish(self, event):
        self.events.append(event)

    async def choose(self, symbols, actions, **kwargs):
        event = await self.engine.submit(symbols=symbols, actions=actions, stream='lab', **kwargs)
        await self.engine.queue.join()
        return next(row for row in self.events if row['type'] == 'live_decision'
                    and row['decision_id'] == event['id'])

    async def test_feedback_after_restart_is_atomic_and_idempotent(self):
        first = await self.choose(['a'], ['one'])
        await self.choose(['b'], ['two'])
        await self.engine.stop()
        engine = LiveEngine(self.db, Associations(self.db), self.publish)
        ident = first['decision_id']
        with self.assertRaises(KeyError):
            await engine.feedback('other', ident, 1)
        self.db.execute("""CREATE TRIGGER fail_credit BEFORE INSERT ON live_events
            WHEN NEW.kind='live_feedback' BEGIN SELECT RAISE(ABORT, 'fail'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            await engine.feedback('lab', ident, 1)
        self.assertEqual(self.db.execute('SELECT count(*) FROM live_credit').fetchone()[0], 0)
        self.db.execute('DROP TRIGGER fail_credit')
        feedback = await engine.feedback('lab', ident, 1)
        self.assertEqual(feedback['action'], 'one')
        self.assertEqual(await engine.feedback('lab', ident, 1), feedback)
        with self.assertRaises(ValueError):
            await engine.feedback('lab', ident, -1)
        self.assertEqual(sum(e['type'] == 'live_feedback' for e in self.events), 1)

    async def test_reset_excludes_old_actions_from_skills(self):
        await self.choose(['old'], ['before'])
        await self.choose(['start'], ['go'], reset_context=True)
        end = await self.choose(['end'], ['finish'])
        await self.engine.feedback('lab', end['decision_id'], 1)
        skills = self.db.execute('SELECT action,child FROM live_skills ORDER BY id').fetchall()
        self.assertEqual(skills, [('finish', 0), ('go', 1)])
        self.assertEqual(self.engine.decisions.status()['transitions'], 1)

    async def test_absent_channel_competes_until_replaced_or_reset(self):
        await self.choose(['start'], ['advance'], text='first')
        for age in range(1, 10):
            step = await self.choose(['same'], ['advance'])
            held = [key for key in step['memory']['keys'] if key.startswith('held/')]
            self.assertEqual(len(held), 1)
            self.assertEqual(step['memory']['ages'][held[0]], age)
        self.assertIn(held[0], step['memory']['extended'])
        replacement = await self.choose(['same'], ['advance'], text='second')
        self.assertNotIn(held[0], replacement['memory']['keys'])
        next_step = await self.choose(['same'], ['advance'])
        self.assertNotIn(held[0], next_step['memory']['keys'])
        self.assertTrue(next_step['memory']['keys'])
        reset = await self.choose(['same'], ['advance'], reset_context=True)
        self.assertFalse(reset['memory']['keys'])

    async def test_unhelpful_missing_channel_can_expire_mid_task(self):
        await self.choose(['start'], ['continue'], text='incidental')
        step = await self.choose(['next'], ['continue'])
        held, = step['memory']['keys']
        with self.db:
            self.db.execute('INSERT INTO live_retention(scope,cue,gain,samples,tick) VALUES (?,?,?,?,?)',
                            (json.dumps([None, 'actions']), held, -20, 10, 2))
        again = await self.choose(['next'], ['continue'])
        self.assertNotIn(held, again['memory']['keys'])

    async def test_return_to_same_state_discounts_only_the_tried_action(self):
        first = await self.choose(['scene'], ['a', 'b'])
        tried = first['action']
        other = 'a' if tried == 'b' else 'b'
        again = await self.choose(['scene'], ['a', 'b'])
        options = again['alternatives']
        self.assertEqual(options[tried]['repeats'], 1)
        self.assertGreater(options[tried]['repeat_cost'], 0.)
        self.assertEqual(options[other]['repeat_cost'], 0.)
        self.assertEqual(self.db.execute('SELECT count(*) FROM live_returns').fetchone()[0], 0)
        reset = await self.choose(['scene'], ['a', 'b'], reset_context=True)
        self.assertEqual(reset['alternatives'][tried]['repeats'], 0)

    async def test_confident_route_can_recover_when_rewards_switch(self):
        for good in ('a', 'b'):
            chosen = []
            for _ in range(32):
                step = await self.choose(['signal'], ['a', 'b'], reset_context=True)
                won = step['action'] == good
                await self.engine.feedback('lab', step['decision_id'], 1 if won else -1,
                                           terminal=True, success=won)
                chosen.append(won)
            self.assertGreaterEqual(sum(chosen[-10:]), 8)
            self.assertLess(step['alternatives'][good]['exploration_scale'], 1.)

    def test_probe_can_decline_a_bad_option_and_accept_an_uncertain_one(self):
        probe = self.engine.decisions.world._probe
        scores = {'a': dict(score=1.), 'b': dict(score=-1., exploration=.1, exploration_scale=.2)}
        warning = dict(action='a', pressure=1.)
        self.assertEqual(probe('a', scores, warning, random.Random(0)), 'a')
        self.assertNotIn('probe', warning)
        scores['b'].update(score=1., exploration=1., exploration_scale=1.)
        self.assertEqual(probe('a', scores, warning, random.Random(0)), 'b')
        self.assertEqual(warning['probe'], 'b')

    async def test_dream_does_not_create_real_experience(self):
        decision = await self.choose(['a'], ['one', 'two'])
        await self.engine.feedback('lab', decision['decision_id'], -1)
        proposal = self.engine.decisions.world.dream()
        self.assertNotEqual(proposal['hypothetical_action'], decision['action'])
        self.assertEqual(self.db.execute('SELECT visits,rated FROM live_moves').fetchall(), [(1, 1)])
        self.assertIsNone(self.engine.decisions.world.dream())

    async def test_an_inquiry_cannot_replace_the_dreams_numeric_trust(self):
        options = ['one', 'two']
        first = await self.choose(['a'], options)
        await self.engine.feedback('lab', first['decision_id'], -1)
        world = self.engine.decisions.world
        proposal = world.dream()
        scope, state = self.db.execute('SELECT scope,state FROM live_alternatives').fetchone()
        inquiry = {a: dict(recall=0., future=0., return_trust=dict(support=.5, weight=.4))
                   for a in options}
        _, scores = world.plan(scope, state, options, dict.fromkeys(options, 0.), random.Random(3),
                               None, inquiry=inquiry,
                               regulation=dict(weights=dict(investigation=.2)))
        self.assertGreater(scores[proposal['hypothetical_action']]['dream']['bonus'], 0)

    async def test_role_transfer_changes_position_and_menu_order_with_new_labels(self):
        # Every choice has a genuine alternative. Neither the first symbol nor
        # the first menu entry is consistently correct.
        for index in range(24):
            a, b = f'a{index}', f'b{index}'
            symbols = [a, a]
            symbols.insert(index % 3, b)
            options = [a, b] if index % 2 else [b, a]
            choice = await self.choose(symbols, options, reset_context=True)
            await self.engine.feedback('lab', choice['decision_id'], 1 if choice['action'] == a else -1)
        for symbols, options, target in [
                (['u', 'v', 'v'], ['u', 'v'], 'v'),
                (['w', 'w', 'x'], ['x', 'w'], 'w'),
                (['y', 'z', 'y'], ['y', 'z'], 'y'),
                (['k', 'm', 'n', 'm'], ['n', 'k', 'm'], 'm')]:
            choice = await self.choose(symbols, options, reset_context=True)
            self.assertEqual(choice['action'], target)
            self.assertIsNotNone(choice['role'])

    async def test_ambiguous_windows_cannot_teach_a_position_by_accident(self):
        choice = await self.choose(['a', 'b', 'a'], ['a', 'b'])
        await self.engine.feedback('lab', choice['decision_id'], 1)
        self.assertIsNone(self.db.execute(
            "SELECT 1 FROM live_role_credit WHERE relation='roles/01'").fetchone())

    async def test_feedback_order_revises_the_same_skill_without_double_counting(self):
        for goal, reverse in [('forward', False), ('reverse', True)]:
            first = await self.choose(['start'], ['step'], goal=goal, reset_context=True)
            last = await self.choose(['end'], ['finish'], goal=goal)
            feedback = [(first['decision_id'], -1), (last['decision_id'], 1)]
            for ident, reward in (reversed(feedback) if reverse else feedback):
                await self.engine.feedback('lab', ident, reward)
                await self.engine.feedback('lab', ident, reward)
            skills = self.db.execute("""SELECT action,successes,failures FROM live_skills
                WHERE scope=? ORDER BY action""", (json.dumps([goal, 'actions']),)).fetchall()
            self.assertEqual(skills, [('finish', 1, 0), ('step', 0, 1)])

    async def test_reversed_replies_preserve_recent_estimates_and_feature_weights(self):
        results = []
        for goal in ('forward', 'reverse'):
            steps = [await self.choose(['x'], ['act'], goal=goal, reset_context=True)
                     for _ in range(3)]
            replies = list(zip(steps, [1, -.25, 0]))
            if goal == 'reverse':
                replies.reverse()
            for step, reward in replies:
                await self.engine.feedback('lab', step['decision_id'], reward)
            scope = json.dumps([goal, 'actions'])
            move = self.db.execute("""SELECT rated,value,error,progress,mean,advantage
                FROM live_moves WHERE scope=?""", (scope,)).fetchone()
            base = self.db.execute("""SELECT value,weight,gain FROM live_credit
                WHERE scope=? AND feature='' """, (scope,)).fetchone()
            results.append((*move, *base))
        for a, b in zip(*results):
            self.assertAlmostEqual(a, b)

    async def test_rated_cost_still_leads_to_reward_and_a_learning_objective(self):
        step = await self.choose(['start'], ['go'])
        await self.engine.feedback('lab', step['decision_id'], -.1)
        end = await self.choose(['end'], ['finish'])
        await self.engine.feedback('lab', end['decision_id'], 1)
        retry = await self.choose(['start'], ['go'], reset_context=True)
        self.assertLess(retry['expected_reward'], 0)
        self.assertGreater(retry['expected_return'], 0)
        self.assertGreater(retry['alternatives']['go']['future'], 0)
        self.assertEqual(retry['objective']['action'], 'finish')
        self.assertIsNotNone(retry['skill'])
        self.assertEqual(self.db.execute(
            'SELECT count(*) FROM live_edges').fetchone()[0], 1)

    async def test_route_matches_new_menu_without_copying_visits_and_yields_to_local_data(self):
        await self.choose(['door'], ['open'])
        end = await self.choose(['inside'], ['finish'])
        await self.engine.feedback('lab', end['decision_id'], 1)
        retry = await self.choose(['door'], ['leave', 'open'], reset_context=True)
        self.assertEqual(retry['action'], 'open')
        self.assertIsNotNone(retry['skill'])
        self.assertGreater(retry['alternatives']['open']['transfer']['future'], 0)
        self.assertEqual(self.db.execute('SELECT sum(visits) FROM live_moves').fetchone()[0], 3)
        await self.engine.feedback('lab', retry['decision_id'], -1)
        local = await self.choose(['door'], ['open', 'leave'], reset_context=True)
        self.assertIsNone(local['alternatives']['open']['transfer'])
        self.assertLess(local['alternatives']['open']['immediate'], 0)
        separate = await self.choose(['door'], ['open', 'leave'], goal='other', reset_context=True)
        self.assertIsNone(separate['alternatives']['open']['transfer'])

    async def test_noisy_sensor_can_reuse_a_prior_skill_and_rate_its_cues(self):
        first = await self.choose(['door', 'open'], ['enter'], sensors=[.50])
        await self.engine.feedback('lab', first['decision_id'], 1)
        again = await self.choose(['door', 'open'], ['enter'], sensors=[.51], reset_context=True)
        transfer = again['alternatives']['enter']['transfer']
        self.assertIsNotNone(transfer)
        self.assertIn('symbol/door', transfer['cues'])
        self.assertIsNotNone(again['skill'])
        await self.engine.feedback('lab', again['decision_id'], -1)
        self.assertLess(self.db.execute("""SELECT gain FROM live_recall_quality
            WHERE feature='symbol/door'""").fetchone()[0], 0)

    async def test_invalid_rewards_do_not_consume_the_receipt(self):
        step = await self.choose(['a'], ['go'])
        for reward in (True, '1', 1.1, -1.1, float('inf'), float('nan')):
            with self.assertRaises(ValueError):
                await self.engine.feedback('lab', step['decision_id'], reward)
        response = await self.engine.feedback('lab', step['decision_id'], 0.)
        self.assertEqual(response['reward'], 0.)

    async def test_transform_forecasts_are_based_on_earlier_readings(self):
        for readings in ([.2, .3], [.5, .4]):
            decision = await self.choose(['a'], ['stay'], sensors=readings)
            if readings[0] == .2:
                self.assertEqual(decision['sensor_forecasts'], [])
        sums = [f for f in decision['sensor_forecasts']
                if f['op'] == 'add' and f['channel'] == 0]
        self.assertTrue(any(abs(f['prediction'] - .9) < 1e-8 for f in sums))
