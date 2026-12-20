import sqlite3
import unittest
from pattern_lab.grounded_session import GroundedSessions

A = '##.\n.#.\n.##'
B = '.##\n.#.\n##.'
PAIR = '\n'.join(x+y for x,y in zip(A.splitlines(), B.splitlines()))


class GroundedStateTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.lab = GroundedSessions(self.db)

    def test_touching_and_byte_chunks(self):
        for key, img, caption in [('a', A, 'one word'), ('b', B, '👋'), ('ab', PAIR, '👋+one word')]:
            self.lab.step('room', key, img, caption)
        result, _ = self.lab.step('room', 'probe', PAIR)
        self.assertEqual(result['text'], '👋+one word')
        self.lab.step('room', 'cue', text='👋')
        self.assertEqual(GroundedSessions(self.db).step('room', 'choice', PAIR)[0]['x'], 3)
        self.assertEqual(self.lab.step('other', 'same', PAIR)[0]['action'], 'wait')

    def test_feedback_and_atomic_retry(self):
        def fail(*args, **kwargs):
            raise RuntimeError('journal failed')
        with self.assertRaises(RuntimeError):
            self.lab.step('a', 'teach', A, 'mark', fail)
        self.assertEqual(self.lab.status('a')['revision'], 0)
        self.lab.step('a', 'teach', A, 'mark')
        result, _ = self.lab.step('a', 'probe', A)
        self.assertEqual(result['text'], 'mark')
        self.lab.feedback('a', 'probe', -1)
        revision = self.lab.status('a')['revision']
        self.lab.feedback('a', 'probe', -1)
        self.assertEqual(self.lab.status('a')['revision'], revision)
        self.assertEqual(self.lab.step('a','new',A)[0]['action'], 'wait')
        with self.assertRaises(ValueError):
            self.lab.step('a','teach',B,'new')

    def test_dream_rollback(self):
        for i in range(80):
            self.lab.step('a', str(i), A, 'old' if i < 48 else 'new')
        report = self.lab.consolidate('structural')
        self.assertTrue(report['accepted'])
        self.lab.rollback('a', report['revision'])
        self.assertEqual(self.lab.step('a', 'probe', A)[0]['text'], 'old')
        with self.assertRaises(ValueError):
            self.lab.rollback('a', report['revision'])

    def test_delayed_speech_survives_reload_and_new_input_cancels(self):
        def record(kind, payload, commit):
            return payload
        self.lab.step('a', 'teach', A, 'mark')
        for choice in ('emit', 'wait'):
            action, _ = self.lab.step('a', choice, A)
            self.assertEqual(action['action'], choice)
            self.lab.feedback('a', choice, -1)
        action, _ = self.lab.step('a', 'timer', A, now=10)
        self.assertEqual(action['action'], 'defer')
        self.assertIsNone(self.lab.deliver(record, now=10.25))
        recovered = GroundedSessions(self.db)
        self.assertEqual(recovered.deliver(record, now=11)['text'], 'mark')
        self.assertIsNone(recovered.deliver(record, now=12))
        recovered.feedback('a', 'timer', 1)
        recovered.step('a', 'second', A, now=12)
        recovered.step('a', 'interrupt', text='mark')
        self.assertIsNone(recovered.deliver(record, now=13))

    def test_shared_row_removal_and_ambiguous_parse(self):
        from pattern_lab.grounding import Grounding
        graph = Grounding()
        graph.teach('###\n#..', 'a')
        graph.teach('###\n..#', 'b')
        scene = '######\n#....#'
        graph.teach(scene, 'ab')
        result = graph.decision(scene)
        self.assertEqual(result['text'], 'ab')
        shared = set(result['evidence'][0]['rows']) & set(result['evidence'][1]['rows'])
        self.assertTrue(shared)
        self.assertEqual(graph.decision(scene, disabled=shared)['action'], 'wait')
        self.assertEqual(graph.decision(scene)['text'], 'ab')
        # A learned whole and two learned parts can explain the same pixels.
        graph = Grounding()
        graph.teach('###', 'whole')
        graph.teach('#', 'part')
        self.assertEqual(graph.decision('###')['action'], 'wait')

    def test_idle_proposal_cannot_undo_intervening_input(self):
        self.lab.step('a', 'teach', A, 'first')
        session, original = self.lab.pending()
        proposal = self.lab.propose(session, original, 'replay')
        self.lab.step('a', 'next', B, 'second')
        self.assertIsNone(self.lab.commit_proposal(session, original, proposal))
        self.assertEqual(self.lab.step('a', 'probe', B)[0]['text'], 'second')

    def test_image_outcomes_are_scored_before_feedback_and_persist(self):
        self.lab.step('a', 'teach', A, 'mark')
        before, _ = self.lab.step('a', 'first', A, task='outcome', outcome=1)
        self.assertEqual(before['probability'], .5)
        self.assertTrue(before['evidence'])
        restored = GroundedSessions(self.db)
        after, _ = restored.step('a', 'probe', A, task='outcome')
        self.assertGreater(after['probability'], before['probability'])
        with self.assertRaises(ValueError):
            restored.step('a', 'first', A, task='outcome', outcome=0)
