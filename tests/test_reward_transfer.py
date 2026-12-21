import random
import unittest
from copy import deepcopy
from examples.reward_transfer import World
from pattern_lab.reward_transfer import AdaptiveCueChoice, CueChoice
from pattern_lab.row_generator import RowGenerator


class RewardTransferTests(unittest.TestCase):
    def test_probe_balance_even_given_cue_and_object_identity(self):
        world = World(302)
        for shift in (False, True):
            probes = world.probes(shift)
            self.assertEqual(len(probes), 64)
            for cue in world.cues:
                side = [target for a,b,text,target in probes if text==cue]
                self.assertEqual(sum(side), len(side)//2)
            for a,b,cue,target in probes:
                self.assertEqual(cue,world.cues[world.category((a,b)[target],shift)])
                self.assertNotEqual(world.category(a,shift),world.category(b,shift))

    def test_adaptive_experts_keep_learning_while_masked(self):
        policy = AdaptiveCueChoice(None,None)
        reference = CueChoice(None,None)
        cue = 'arbitrary'
        selected = ((('a','b'),), .8, 'learned')
        for reward in [0,0,1,0,1,1]:
            policy.loss_advantage = -1
            policy.reinforce(cue, selected, reward)
            reference.reinforce(cue, selected, reward)
            self.assertEqual(policy.weights, reference.weights)
        frozen = deepcopy(policy.weights)
        policy.choose(cue, (selected, selected), lesion=True)
        self.assertEqual(policy.weights, frozen)

    def test_generator_recombines_observed_rows(self):
        gen = RowGenerator()
        gen.observe('#.\n.#')
        gen.observe('.#\n#.')
        rng = random.Random(37)
        self.assertEqual({gen.draw(rng) for _ in range(100)},
                         {'#.\n.#','.#\n#.','#.\n#.','.#\n.#'})
