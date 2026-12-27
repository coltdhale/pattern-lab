import unittest

from pattern_lab.shared_residence import SharedResidence
from pattern_lab.shared_world import SharedWorld


class Worker:
    def __init__(self, move, speech='wait'):
        self.move, self.speech, self.calls = move, speech, []

    def call(self, op, **kwargs):
        self.calls.append((op, kwargs))
        if op == 'experience':
            return {'reward': 0}
        item = kwargs['input']
        options = item.get('actions')
        action = self.move if options else self.speech
        return dict(action=action, active=[], count={}, id=1, memory=0,
                    reason='acted' if options else ('emitted' if action.startswith('say/') else 'silent'),
                    resources={}, rule=None, score=None, skill=None, strategy='', timing={},
                    votes={option: 0 for option in options} if options else {})


class SharedResidenceTests(unittest.TestCase):
    def test_independent_workers_receive_local_views_and_learn_after_actions(self):
        world = SharedWorld.create(width=3, height=1)
        world.state['objects']['stone'] = [0,0]
        first, second = Worker('wait', 'say/hello'), Worker('wait')
        residence = SharedResidence(world, {'a': first, 'b': second})
        report = residence.step(0, 100)
        self.assertEqual(report['a']['sent'], 'hello')
        self.assertEqual(report['b']['after']['inbox'], [{'sender':'a', 'text':'hello'}])
        self.assertEqual(first.calls[-1][0], 'experience')
        self.assertEqual(second.calls[-1][0], 'experience')
        self.assertNotEqual(report['a']['before']['position'], report['b']['before']['position'])

    def test_worker_identity_cannot_be_shared(self):
        worker = Worker('wait')
        with self.assertRaises(ValueError):
            SharedResidence(SharedWorld.create(), {'a': worker, 'b': worker})

    def test_silent_control_records_but_does_not_deliver_the_message(self):
        world = SharedWorld.create(width=3, height=1)
        world.state['objects']['stone'] = [0,0]
        residence = SharedResidence(world, {'a': Worker('wait', 'say/hello'), 'b': Worker('wait')}, messages='silent')
        report = residence.step(0, 100)
        self.assertEqual(report['a']['sent'], 'hello')
        self.assertEqual(report['a']['delivered'], '')
        self.assertEqual(report['b']['after']['inbox'], [])
