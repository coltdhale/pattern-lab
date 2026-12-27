import unittest

from pattern_lab.shared_world import SharedWorld


class SharedWorldTests(unittest.TestCase):
    def test_collision_resolution_and_private_messages(self):
        world = SharedWorld.create(width=3, height=1)
        before = world.observe('a')
        world.step({'a': {'move': 'east', 'message': 'hello'}, 'b': {'move': 'west'}})
        self.assertEqual(world.observe('a')['position'], [0, 0])
        self.assertEqual(world.observe('b')['position'], [2, 0])
        self.assertEqual(world.observe('a')['inbox'], [])
        self.assertEqual(world.observe('b')['inbox'], [{'sender':'a', 'text':'hello'}])
        self.assertEqual(before['tick'], 0)

    def test_validation_is_atomic_and_snapshot_is_independent(self):
        world = SharedWorld.create()
        snapshot = world.snapshot()
        with self.assertRaises(ValueError):
            world.step({'a': {'move':'east'}, 'b': {'message':'x'*257}})
        self.assertEqual(world.snapshot(), snapshot)
        snapshot['actors']['a']['position'][0] = 4
        self.assertEqual(world.observe('a')['position'], [0,0])

    def test_object_can_move_between_agents_without_shared_inventory(self):
        world = SharedWorld.create(width=3, height=1)
        world.state['objects']['object'] = [0,0]
        world.step({'a': {'interact':'take/object'}, 'b': {}})
        self.assertEqual(world.observe('a')['hand'], 'object')
        self.assertNotIn('hand', world.observe('b')['nearby'].get('a', {}))
        world.step({'a': {'move':'east', 'interact':'drop'}, 'b': {}})
        world.step({'a': {'move':'west'}, 'b': {'move':'west', 'interact':'take/object'}})
        self.assertEqual(world.observe('b')['hand'], 'object')
