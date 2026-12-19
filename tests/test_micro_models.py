import unittest
from copy import deepcopy

from pattern_lab.micro_models import PatchAutoencoder


class PatchAutoencoderTests(unittest.TestCase):
    def test_train_reconstruct_and_freeze(self):
        patch = [0, 1, 0, 0, 1, 0, 0, 1, 0]
        model = PatchAutoencoder()
        before = model.loss(patch)
        weights = deepcopy(model.encoder)
        for _ in range(200):
            model.observe(patch)
        self.assertNotEqual(weights, model.encoder)
        self.assertLess(model.loss(patch), before)
        frozen = deepcopy(model.__dict__)
        self.assertEqual(len(model.encode(patch)), 4)
        self.assertEqual(len(model.reconstruct(patch)), 9)
        self.assertEqual(model.__dict__, frozen)

    def test_invalid_patch_does_not_mutate(self):
        model = PatchAutoencoder()
        before = deepcopy(model.__dict__)
        with self.assertRaises(ValueError):
            model.observe([float('nan')] * 9)
        self.assertEqual(model.__dict__, before)
