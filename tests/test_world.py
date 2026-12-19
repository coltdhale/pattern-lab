import json
import sqlite3
import unittest

from pattern_lab.policy import ActionValues, RoomAgent, run_episode
from pattern_lab.world import RoomCondition, RoomWorld


class RoomWorldTests(unittest.TestCase):
    def test_hidden_target_and_delayed_cue(self):
        world = RoomWorld(seed=3)
        first = world.reset(condition=RoomCondition(0, 0, delayed=True))
        second = world.reset(condition=RoomCondition(1, 1, delayed=True))
        self.assertEqual(first, second)  # Same visible scene, opposite target.
        self.assertIsNone(second[0].text)
        transition = world.step('wait')
        self.assertFalse(transition.done)
        self.assertLess(transition.reward, 0)
        self.assertEqual(transition.frames[0].text, world.cues[1])
        self.assertIsNone(transition.frames[1].text)
        self.assertTrue(world.step('right').success)

    def test_movement_and_reversal(self):
        for reversed_controls, action in ((False, 'left'), (True, 'right')):
            world = RoomWorld(mode='movement', reverse_controls=reversed_controls)
            world.reset(condition=RoomCondition(0, 0, start=2))
            first = world.step(action)
            self.assertEqual(first.frames[0].sensors, (.25,))
            self.assertEqual(world.step(action).frames[0].sensors, (0.,))
            self.assertTrue(world.step('touch').success)
            with self.assertRaises(ValueError):
                world.step('touch')

    def test_limits_and_seed(self):
        world = RoomWorld(seed=2)
        first = world.reset(seed=8)
        self.assertEqual(first, world.reset(seed=8))
        with self.assertRaises(ValueError):
            world.step('unlisted_action')
        for _ in range(world.max_steps):
            result = world.step('wait')
        self.assertTrue(result.done)
        self.assertFalse(result.success)


class ActionValueTests(unittest.TestCase):
    def test_delayed_credit(self):
        policy = ActionValues(('left', 'wait'))
        policy.update(('cue-missing',), 'wait', -.03, ('cue-present',), 'left')
        policy.update(('cue-present',), 'left', 1.)
        self.assertGreater(policy.values(('cue-missing',))['wait'], 0)
        self.assertFalse(policy.traces)

    def test_bounded_contexts(self):
        policy = ActionValues(('left', 'right'), max_models=1)
        policy.update(('one',), 'left', 1.)
        policy.update(('two',), 'right', 1.)
        self.assertEqual(len(policy.weights), 1)
        self.assertEqual(policy.capacity_skips, 1)


class RoomAgentTests(unittest.TestCase):
    def test_checkpoint_resume_and_frozen_evaluation(self):
        conditions = [RoomCondition(target, side, delayed=repetition % 2 == 0)
                      for repetition in range(6)
                      for target in range(2) for side in range(2)]
        with sqlite3.connect(':memory:') as db1, sqlite3.connect(':memory:') as db2:
            world1, world2 = RoomWorld(7), RoomWorld(7)
            original = RoomAgent(db1, world1.actions, 7)
            resumed = RoomAgent(db2, world2.actions, 7)
            for condition in conditions[:12]:
                self.assertEqual(run_episode(world1, original, condition, trace=True),
                                 run_episode(world2, resumed, condition, trace=True))
            resumed.checkpoint()
            resumed = RoomAgent.load(db2)
            for condition in conditions[12:]:
                self.assertEqual(run_episode(world1, original, condition, trace=True),
                                 run_episode(world2, resumed, condition, trace=True))
            self.assertEqual(original.policy.snapshot(), resumed.policy.snapshot())
            self.assertEqual(original.sensory.status(), resumed.sensory.status())
            resumed.checkpoint()
            before = resumed.policy.snapshot()
            observations = resumed.sensory.lab.steps
            run_episode(world2, resumed, conditions[0], learn=False)
            self.assertEqual(before, resumed.policy.snapshot())
            self.assertEqual(observations, resumed.sensory.lab.steps)

    def test_reward_graph_checkpoint(self):
        world = RoomWorld(1)
        with sqlite3.connect(':memory:') as db:
            agent = RoomAgent(db, world.actions, 1, representation='hierarchy')
            for _ in range(10):
                for target in range(2):
                    for side in range(2):
                        run_episode(world, agent, RoomCondition(target, side))
            before = json.loads(json.dumps(agent.policy.snapshot()))
            agent.checkpoint()
            restored = RoomAgent.load(db)
            self.assertEqual(before, json.loads(json.dumps(restored.policy.snapshot())))
            condition = RoomCondition(0, 1)
            self.assertEqual(run_episode(world, agent, condition, trace=True),
                             run_episode(world, restored, condition, trace=True))
