import random
import unittest

from examples.continuous_workshop import Task, Workshop
from examples.integrated_challenge import Agent


class ContinuousWorkshopTests(unittest.TestCase):
    def test_repeated_observations_still_reach_sensory_learner(self):
        agent = Agent(0, 'planner', cache_observations=False)
        self.addCleanup(agent.close)
        world = Workshop(random.Random(0), ('a', 'b', 'c', 'd'), Task('test'), 0)
        for _ in range(6):
            agent.encode(world.scene(), True)
        self.assertEqual(agent.sensory.lab.steps, 6)
        self.assertFalse(agent.cache)

    def test_hidden_target_has_no_visible_cue_after_inspection(self):
        task = Task('test', covered=True, fleeting=True)
        worlds = [Workshop(random.Random(0), ('a', 'b', 'c', 'd'), task, i) for i in (0, 1)]
        self.assertNotEqual(worlds[0].scene().cue, worlds[1].scene().cue)
        self.assertTrue(all(w.step('interact') == (False, -.02) for w in worlds))
        self.assertEqual(worlds[0].scene(), worlds[1].scene())
        rewards = {w.step('left')[1] for w in worlds}
        self.assertEqual(rewards, {-1, 1})
