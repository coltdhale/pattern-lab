import unittest
from pattern_lab.challenge_world import ChallengeWorld


class ChallengeWorldTests(unittest.TestCase):
    def test_full_trajectory_and_reset(self):
        world = ChallengeWorld(seed=5)
        obs = world.reset(29)
        while obs.position:
            obs, _, _ = world.step('left')
        obs, _, _ = world.step('interact')
        self.assertTrue(obs.switch_on)
        while obs.position < world.width - 1:
            obs, _, _ = world.step('right')
        obs, _, _ = world.step('interact')
        self.assertTrue(obs.door_open)
        obs, _, _ = world.step('interact')
        side = 'left' if world.target == world.left_mark else 'right'
        obs, _, _ = world.step(side)
        self.assertTrue(obs.carried)
        while obs.position:
            obs, _, _ = world.step('left')
        obs, reward, done = world.step('interact')
        self.assertTrue(done)
        self.assertEqual(reward, 1)
        self.assertEqual(obs.feedback, 'goal complete')
        obs = world.reset(30)
        self.assertFalse(obs.carried)
        self.assertFalse(world.selecting)

    def test_reversed_controls_and_timeout(self):
        world = ChallengeWorld(seed=1, reverse=True, width=7)
        initial = world.reset(2)
        later, _, _ = world.step('left')
        self.assertEqual(later.position, min(initial.position + 1, 6))
        for _ in range(31):
            later, reward, done = world.step('wait')
        self.assertTrue(done)
        self.assertEqual(reward, -1)
