"""Repeatable childhood checks. All state here is disposable."""
from hashlib import sha256
import io
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pattern_lab.library import Library
from pattern_lab.network_view import graph
from pattern_lab.playground import Playground, create, REQUEST_MOVES
from pattern_lab.resident_worker import Student, Exploration

if sys.platform == 'linux':
    from pattern_lab import resident, journal
    from ops import lineage, import_library


@unittest.skipUnless(sys.platform == 'linux', 'Linux supervisor')
class Archives(unittest.TestCase):
    def test_fork_preserves_state_checks_hash_and_refuses_overwrite(self):
        with TemporaryDirectory() as folder, patch.object(resident, 'HOME', Path(folder)):
            state = dict(resident.initial_state(), events=25, playground=create())
            buf = io.BytesIO()
            resident.send(buf, resident.encoded(state))
            image = b'SQLite format 3\0test'
            resident.send(buf, image)
            raw = buf.getvalue()
            digest = sha256(raw).hexdigest()
            with self.assertRaises(ValueError):
                resident.fork(io.BytesIO(raw), 'test', '0'*64)
            resident.fork(io.BytesIO(raw), 'test', digest)
            restored, copy = resident.restore()
            self.assertEqual(copy, image)
            self.assertEqual(restored.pop('lineage')[0]['digest'], digest)
            self.assertEqual(restored, state)
            with self.assertRaises(FileExistsError):
                resident.fork(io.BytesIO(raw), 'test', digest)
            self.assertEqual(resident.restore()[1], image)

    def test_capture_trims_journal_and_detects_modification(self):
        with TemporaryDirectory() as folder, patch.object(resident, 'HOME', Path(folder)), \
                patch.object(lineage, 'VAULT', Path(folder)/'vault'):
            resident.checkpoint(dict(resident.initial_state(), saved=8, events=17), b'SQLite format 3\0')
            resident.journal(dict(topic='Fork', events=16, at=6))
            resident.journal(dict(number=17, at=7))
            resident.journal(dict(number=18, at=9))
            lineage.capture('trial', source=Path(folder))
            self.assertEqual(lineage.verify('trial')['decisions'], 17)
            with self.assertRaises(FileExistsError):
                lineage.capture('trial', source=Path(folder))
            log = lineage.VAULT/'trial'/'actions.jsonl'
            self.assertEqual(len(log.read_text().splitlines()), 2)
            log.chmod(0o600)
            log.write_text('')
            with self.assertRaises(ValueError):
                lineage.verify('trial')
            with self.assertRaises(ValueError):
                lineage.label('../overlap')

    def test_segments_survive_capture_and_a_concurrent_append(self):
        with TemporaryDirectory() as folder, patch.object(resident, 'HOME', Path(folder)), \
                patch.object(lineage, 'VAULT', Path(folder)/'vault'), \
                patch.object(journal, 'ROLLOVER', 1), \
                patch.object(journal.shutil, 'disk_usage', return_value=unittest.mock.Mock(free=2**36)):
            path = Path(folder)
            for number in range(1, 4):
                resident.journal(dict(number=number, at=number))
                state = dict(resident.initial_state(), saved=number, events=number)
                resident.checkpoint(state, b'SQLite format 3\0')
                journal.rollover(path, state, 2)
            self.assertEqual(len(list(path.glob('actions-*.jsonl'))), 2)
            resident.journal(dict(number=4, at=4))
            lineage.capture('trial', source=path)
            self.assertEqual(lineage.verify('trial')['decisions'], 3)
            log = lineage.VAULT/'trial'/'actions.jsonl'
            self.assertEqual([json.loads(s)['number'] for s in log.read_text().splitlines()], [1,2,3])
            sealed = next(path.glob('actions-*.jsonl'))
            sealed.write_bytes(b'!' + sealed.read_bytes()[1:])
            with self.assertRaisesRegex(ValueError, 'checksum'):
                lineage.capture('corrupt', source=path)
            self.assertFalse((lineage.VAULT/'corrupt').exists())

    def test_interrupted_rollover_leaves_a_complete_live_log(self):
        with TemporaryDirectory() as folder, patch.object(resident, 'HOME', Path(folder)), \
                patch.object(journal, 'ROLLOVER', 1), \
                patch.object(journal.shutil, 'disk_usage', return_value=unittest.mock.Mock(free=2**36)):
            path = Path(folder)
            state = dict(saved=1, events=1)
            resident.journal(dict(number=1))
            journal.rollover(path, state, 0)
            self.assertFalse(list(path.glob('actions-*.jsonl')))
            with patch.object(journal, '_sync', side_effect=OSError), self.assertRaises(OSError):
                journal.rollover(path, state, 2)
            resident.journal(dict(number=2))
            sealed = next(path.glob('actions-*.jsonl'))
            self.assertEqual(json.loads(sealed.read_text()), dict(number=1))
            self.assertEqual(len((path/'actions.jsonl').read_text().splitlines()), 2)

    def test_segment_links_cannot_choose_a_path(self):
        with TemporaryDirectory() as folder:
            def fetch(name):
                self.assertEqual(name, 'actions.jsonl')
                (Path(folder)/name).write_text('{"topic":"Segment","previous":"../other","bytes":1}\n')
            with self.assertRaisesRegex(ValueError, 'header'):
                journal.assemble(Path(folder), fetch)

    def test_offline_import_rejects_unverified_edition(self):
        with TemporaryDirectory() as folder:
            book = dict(id=999, file='999.txt', sha256='0'*64)
            with self.assertRaises(FileNotFoundError):
                import_library.import_book(book, Path(folder), offline=True)
            (Path(folder)/book['file']).write_bytes(b'0')
            with self.assertRaises(ValueError):
                import_library.import_book(book, Path(folder), offline=True)


class Classroom(unittest.TestCase):
    def test_empty_library_and_delivery_order(self):
        with TemporaryDirectory() as folder:
            world = Playground(create(), Library(Path(folder)))
            world.s['tile'] = 6
            self.assertNotIn('open book grammar', world.menu())
            self.assertIn('read', world.menu())
        world = Playground(create())
        world.s['items'] = {'rope':11}
        world.act('request')
        self.assertIn('wanted/rope', world.observation()['symbols'])
        self.assertNotIn('request', world.menu())
        for action in ['east','east','take','west','west']:
            world.act(action)
            self.assertIsNone(world.s['delivery'])
        self.assertEqual(world.observation()['goal'], 'delivery')
        world.act('trade')
        self.assertIs(world.s['delivery'], True)
        self.assertNotIn('goal', world.observation())
        world.act('wait')
        self.assertIsNone(world.s['delivery'])

    def test_wrong_item_and_timeout(self):
        world = Playground(create())
        world.act('request')
        for action in ['east','east','take','west','west','trade']:
            world.act(action)
        self.assertIs(world.s['delivery'], False)
        world = Playground(create())
        world.act('request')
        for _ in range(REQUEST_MOVES):
            world.act('wait')
        self.assertIs(world.s['delivery'], False)
        self.assertIsNone(world.s['request'])

    @unittest.skipUnless(Path('library/books/19994.txt').is_file(), 'Run the library importer first')
    def test_original_books_bookmarks_revisits_and_lookup(self):
        books = Library()
        self.assertEqual(len(books.meta), 4)
        self.assertTrue(all(0 < len(p) <= 170 for book in books.books.values() for p in book))
        world = Playground(create(), books)
        with self.assertRaises(ValueError):
            world.act('open book stories')
        world.s['tile'] = 12
        world.act('open book stories')
        self.assertNotIn('previous page',world.menu())
        world.act('next page')
        world.act('open book science')
        world = Playground(json.loads(json.dumps(world.s)), books)
        self.assertEqual(world.act('open book stories'), ['reading','stories',2])
        desk = world.s['library']
        self.assertEqual(desk['excerpt'], books.books['stories'][1])
        world.act('reread')
        self.assertEqual(desk['reads'], 5)
        self.assertEqual(len(desk['seen']['stories']), 2)
        world.s['hand'] = 'bell'
        world.act('look up bell')
        self.assertIn('bell',desk['excerpt'].lower())
        world.s['hand'] = 'no-such-thing-123'
        self.assertIsNone(world.act('look up no-such-thing-123'))
        self.assertEqual(desk['reads'],6)


class Discovery(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.item = dict(sensors=[.5],stream='playground',actions=['step'])

    def test_predict_before_observing_and_discount_repetition(self):
        exp = Exploration(self.db)
        for n in range(80):
            exp.record(self.item,'step')
            result = exp.observe(['x'], ['one'])
            if not n:
                self.assertIsNone(result['correct'])
            if n == 3:
                self.assertGreater(result['progress'],0)
        self.assertEqual(result['hits'], 79)
        self.assertLess(result['progress'], .001)
        self.assertEqual(self.db.execute('SELECT count(*) FROM play_frames').fetchone()[0],64)
        exp = Exploration(self.db)
        exp.record(self.item, 'step')
        result = exp.observe(['y'], [])
        self.assertFalse(result['correct'])
        self.assertEqual(result['expected'], ['x'])
        self.assertEqual(result['progress'], 0)

    def test_replay_excludes_constant_inputs_and_does_not_score_proposals(self):
        student = Student(self.db)
        for nodes in [['a','b','all'],['all'],['a','b','all'],['all']]:
            student.explorer.record(self.item,'step')
            student.explorer.observe(None,nodes)
        self.assertEqual(student.review()['recurring'], 1)
        self.assertEqual(self.db.execute('SELECT a,b FROM pathway_pairs').fetchall(), [('a','b')])
        self.assertEqual(graph(student.engine)['evaluated'], 0)
        self.assertEqual(student.review()['recurring'], 0)

    async def test_delivery_credit_survives_intermediate_save(self):
        student = Student(self.db)
        await student.engine.start()
        self.addAsyncCleanup(student.engine.stop)
        for i in range(4):
            await student.decide(dict(self.item,goal='delivery'),[i,100+i])
            await student.experience(['pos', i],task=True,success=True if i==3 else None)
            student.snapshot()
        self.assertEqual(self.db.execute('SELECT count(*) FROM live_returns WHERE outcome=1').fetchone()[0],4)
        self.assertGreater(graph(student.engine)['counts'].get('Skill',0),0)
