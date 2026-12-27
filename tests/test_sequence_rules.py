import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from examples.continual_language import curriculum
from examples.lifelong_lessons import course
from examples.replay_lessons import BOOK, read_book, replay
from pattern_lab.associations import Associations
from pattern_lab.live import LiveEngine
from pattern_lab.sequence_rules import SequenceRules
from pattern_lab.text_stream import TextStream


class LearnedRules(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.model = SequenceRules(self.db)

    def show(self, prompt, answer):
        guesses = self.model.predict('feed', prompt)
        self.model.learn('feed', prompt, answer, guesses)

    def test_distinct_support_required_and_later_error_counts(self):
        self.show('swap sun moon', 'moon + sun')
        self.show('swap day night', 'night + day')
        self.show('swap day night', 'night + day')
        self.assertEqual(self.model.status()['confirmed'], 0)
        self.show('swap x y', 'y + x')
        p, = self.model.predict('feed', ['swap', 'right', 'left'])
        self.assertEqual(p.value, 'left + right')
        self.assertEqual(p.hits, 1)
        self.show('swap a b', 'a + b')
        self.assertEqual(self.model.status()['confirmed'], 0)

    def test_new_facts_change_multiple_hops_without_a_new_demonstration(self):
        for i in range(4):
            self.model.remember('feed', i*2, [f'm{i}', 'f1', f'n{i}'])
            self.model.remember('feed', i*2+1, [f'n{i}', 'f2', f'o{i}'])
            if i < 3:
                self.show(f'f0 m{i}', f'out o{i}')
        p, = self.model.predict('feed', 'f0 m3')
        self.assertEqual((p.value, p.observations), ('out o3', (6, 7)))
        self.model.remember('feed', 8, 'm3 f1 n2')
        p, = self.model.predict('feed', 'f0 m3')
        self.assertEqual((p.value, p.observations), ('out o2', (8, 5)))
        self.assertFalse(self.model.predict('unrelated', 'f0 m3'))
        self.assertIsNone(self.model.predict('feed', 'f0 m9')[0].value)

    def test_punctuation_prevents_a_prompt_becoming_a_statement(self):
        for i in range(4):
            self.model.remember('feed', i*2, f'L{i} aligns with R{i}.')
            self.model.remember('feed', i*2+1, f'What aligns with R{i}?')
            if i < 3:
                self.show(f'What aligns with R{i}?', f'L{i}')
        p, = self.model.predict('feed', 'What aligns with R3?')
        self.assertEqual(p.value, 'L3')

    def test_byte_trials_continue_across_reload(self):
        stream = TextStream.load(self.db)
        stream.observe('ab' * 25, 'a')
        stream.save(self.db)
        other = TextStream.load(self.db)
        self.assertEqual(other.previous, {})
        for m in (stream, other):
            m.observe('abba', 'b')
        self.assertEqual(other.bytes_seen, stream.bytes_seen)
        for a, b in zip(stream.models, other.models):
            self.assertEqual(a.snapshot(), b.snapshot())

    def test_saved_text_sets_and_boundaries(self):
        self.assertEqual(len(read_book(BOOK)), 350)
        self.assertEqual(sum(len(lines) for lines in read_book(BOOK)), 580)
        self.assertEqual(sum(1 + (kind == 'teach') for kind, _, _ in course(BOOK)
                             if kind != 'boundary'), 1099)
        for seed in [1000, 1001, *range(92000, 92020)]:
            facts, pairs, probes, changes, followups = curriculum(seed)
            self.assertEqual(list(map(len, (facts, pairs, probes, changes, followups))), [40, 35, 45, 5, 10])
            taught = {pair[0] for pair in pairs}
            self.assertTrue(all(query not in taught for name, query, *_ in probes if name != 'repeat'))


class Replay(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / 'lessons.txt'
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)

    async def test_resume_and_no_external_calls(self):
        self.path.write_text('tag a\na\n\ntag b\nb\n\ntag c\nc\n')
        with patch('pattern_lab.live.URL', 'not-used'), patch('pattern_lab.live.stream_chat') as mock:
            self.assertEqual((await replay(self.db, self.path, limit=2))['inputs'], 4)
            self.assertEqual((await replay(self.db, self.path))['inputs'], 2)
            self.assertEqual((await replay(self.db, self.path))['inputs'], 0)
            with self.path.open('a') as f:
                f.write('\ntag omega\n')
            self.assertEqual((await replay(self.db, self.path))['inputs'], 1)
            mock.assert_not_called()
        replies = [json.loads(row[0]) for row in self.db.execute(
            "SELECT payload FROM live_events WHERE kind='output'")]
        self.assertEqual(replies[-1]['text'], 'omega')
        self.assertEqual(replies[-1]['source'], 'sequence_rule')
        self.path.write_text('different')
        with self.assertRaises(ValueError):
            await replay(self.db, self.path)

    async def test_error_does_not_advance_cursor_or_save_part_of_block(self):
        self.path.write_text('first\n' + 'x'*2001)
        with self.assertRaises(ValueError):
            await replay(self.db, self.path)
        for table in ['lesson_progress', 'sequence_rows', 'live_events', 'live_decisions']:
            self.assertEqual(self.db.execute(f'SELECT count(*) FROM {table}').fetchone()[0], 0)

    async def test_positive_one_step_feedback_can_teach_an_ordered_role(self):
        events = []

        async def publish(event):
            events.append(event)

        engine = LiveEngine(self.db, Associations(self.db), publish, allow_external=False)
        await engine.start()
        try:
            for token in 'xyz':
                obs = await engine.submit(symbols=['pick',token], actions=[token], reset_context=True)
                await engine.queue.join()
                for _ in range(2):
                    await engine.feedback('rest', obs['id'], 1, terminal=True, success=True)
            prediction, = engine.sequences.predict('rest', 'pick alpha')
            self.assertEqual((prediction.value, prediction.hits), ('alpha', 1))
            events.clear()
            await engine.submit(text='pick alpha', reset_context=True)
            await engine.queue.join()
            self.assertEqual([e['word'] for e in events if e['type']=='output'], ['alpha'])
        finally:
            await engine.stop()
