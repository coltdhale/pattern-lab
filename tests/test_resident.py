"""Use disposable databases and child processes. Never touch the live volumes."""
import io
import json
from pathlib import Path
import random
import sqlite3
import struct
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from examples.interval_learning import attempt
from pattern_lab.elapsed import ElapsedSense
from pattern_lab.isolation import receive
from pattern_lab.network_view import graph, stats
from pattern_lab.resident_worker import Student, retire_receipts

if sys.platform == 'linux':
    import ctypes
    import signal
    from pattern_lab import resident


class Development(unittest.IsolatedAsyncioTestCase):
    @unittest.skipUnless(sys.platform == 'linux', 'Linux supervisor')
    def test_speed_scales_only_simulation_time(self):
        worker = unittest.mock.Mock()
        worker.child.poll.return_value = None
        with patch.object(time, 'monotonic', return_value=30.) as clock:
            session = resident.Residence({'active': 15.}, worker, speed=4)
            clock.return_value = 33.
            self.assertEqual(session.active(), 27.)
            waits = []
            def sleep(delay):
                waits.append(delay)
                clock.return_value += delay
            with patch.object(time, 'sleep', sleep):
                session.wait(2.)
            self.assertEqual(sum(waits), .5)
            self.assertEqual(session.active(), 29.)
            session.pace_anchor = clock.return_value
            clock.return_value += .25
            with patch.object(time, 'sleep', sleep):
                session.wait(2.)
            self.assertEqual(sum(waits), .75)
        for speed in (float('nan'), float('inf'), -1., 0.):
            with self.assertRaises(ValueError):
                resident.Residence({'active': 0}, worker, speed)

    def test_disk_latency_cannot_advance_the_body_clock(self):
        worker = unittest.mock.Mock(initial={})
        with patch.object(time, 'monotonic', return_value=30.) as clock:
            session = resident.Residence({'active': 15.}, worker, speed=4)
            clock.return_value += 1
            def write(*_, **kwargs):
                clock.return_value += 20
                return 4096
            with patch.object(resident, 'checkpoint', side_effect=write):
                session.save()
            self.assertEqual(session.active(), 19.)
            self.assertEqual(session.state['active'], session.active())
            self.assertEqual(session.count['bytes'], 4096)

    def test_clock_only_counts_within_stream_and_keeps_prior_estimate(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        clock = ElapsedSense(db, None)
        self.assertIsNone(clock.observe('a', (0, 100))['gap'])
        self.assertIsNone(clock.observe('b', (1, 100))['gap'])
        result = clock.observe('a', (2, 50))
        self.assertEqual(result['gap'], 2)
        self.assertIsNone(result['expected'])
        restored = ElapsedSense(db, None)
        result = restored.observe('a', (4, 50000))
        self.assertEqual(result['expected'], 2)
        self.assertIsNone(result['gap'])
        with self.assertRaises(ValueError):
            restored.observe('a', (3, 50001))

    async def test_learns_both_interval_mappings_from_feedback(self):
        rng = random.Random(200)
        delays = [rng.choice([1.35, 5.25]) for _ in range(40)]
        for reverse in (True, False):
            wins = await attempt(delays, True, reverse)
            self.assertGreaterEqual(sum(wins[-20:]), 18)
            self.assertGreater(sum(wins), sum(await attempt(delays, False, reverse)))

    def test_one_dot_for_every_retained_definition_even_above_2400(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        engine = Student(db).engine
        initial = graph(engine)['total']
        db.executemany("""INSERT INTO live_skills(id, action, child, successes, failures)
                          VALUES (?, 'move', 0, 1, 0)""", ((i,) for i in range(1, 3001)))
        grown = graph(engine)
        self.assertEqual(grown['total'], initial+3000)
        self.assertEqual(sum(n['kind'] == 'Skill' for n in grown['nodes'].values()), 3000)
        db.execute('UPDATE live_skills SET failures=1 WHERE id <= 2500')
        self.assertEqual(graph(engine)['total'], initial+500)

    async def test_retire_whole_episodes_keeps_skills_and_clock(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        student = Student(db)
        engine = student.engine
        await engine.start()
        self.addAsyncCleanup(engine.stop)
        for step in range(10):
            first = step % 2 == 0
            await student.decide(dict(stream='pulse', sensors=[1.0], goal='time',
                                 reset_context=first, actions=['watch'] if first else ['blue']),
                                 [step, 1000+step])
            await student.rate(0 if first else 1, not first, None if first else True)
        before = graph(engine)
        self.assertGreater(before['counts']['Skill'], 0)
        self.assertEqual(before['total'], sum(n['kind'] != 'Input' for n in before['nodes'].values()))
        self.assertEqual(before['edges'], sum(len(n['parents']) for n in before['nodes'].values()))
        for node in before['nodes'].values():
            self.assertTrue(all(parent in before['nodes'] for parent in node['parents']))
        ids = db.execute('SELECT id FROM live_decisions ORDER BY id').fetchall()
        retire_receipts(db, keep=3)
        self.assertEqual(db.execute('SELECT id FROM live_decisions ORDER BY id').fetchall(),
                         ids[-4:])
        self.assertEqual(stats(engine)['decisions'], 10)
        self.assertEqual(graph(engine), before)
        for table in ('live_returns', 'live_skill_votes'):
            self.assertFalse(db.execute(f'SELECT 1 FROM {table} WHERE endpoint<?', ids[-4]).fetchone())
        image = student.snapshot()
        copy = sqlite3.connect(':memory:')
        self.addCleanup(copy.close)
        copy.deserialize(image)
        resumed = Student(copy)
        self.assertEqual(stats(resumed.engine)['decisions'], 10)
        self.assertEqual(graph(resumed.engine)['counts'], before['counts'])


@unittest.skipUnless(sys.platform == 'linux', 'Linux supervisor')
class Containment(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        settings = patch.multiple(resident, HOME=self.root, FEED=self.root)
        settings.start()
        self.addCleanup(settings.stop)

    def test_rejects_bad_actions_and_excess_data(self):
        keys = 'active count id memory reason resources rule score skill strategy timing votes'
        message = dict.fromkeys(keys.split())
        message.update(action='left', reason='acted', active=[], votes={'left':1})
        self.assertEqual(resident.check_decision(message, ['left']), 'left')
        message.update(action='right')
        with self.assertRaises(ValueError):
            resident.check_decision(message, ['left'])
        message.update(reason='emitted')
        for action in ('run', 'say/one\ntwo', 'say/' + 'a'*512):
            with self.assertRaises(ValueError):
                resident.check_decision(dict(message, action=action), None)
        with self.assertRaises(ValueError):
            receive(io.BytesIO(struct.pack('!I', 2049)), 2048)
        with self.assertRaises(EOFError):
            receive(io.BytesIO(struct.pack('!I', 2) + b'x'), 2048)

    def test_worker_timeout_locks_persistently_and_preserves_checkpoint(self):
        state = resident.initial_state()
        resident.checkpoint(state, b'old')
        resident.checkpoint(state, b'latest')
        self.assertTrue((self.root/'previous.kev').read_bytes().endswith(b'old'))
        def timeout(*args, **kwargs):
            with resident.deadline(.02):
                time.sleep(1)
        with patch.object(resident, 'Worker') as worker:
            # Restore the runner's signal handlers regardless of test outcome.
            for sig in (signal.SIGTERM, signal.SIGINT):
                self.addCleanup(signal.signal, sig, signal.getsignal(sig))
            worker.return_value.call.side_effect = timeout
            with self.assertRaises(TimeoutError):
                resident.supervise()
            worker.return_value.close.assert_called_once()
            self.assertEqual(resident.restore(), (state, b'latest'))
            self.assertEqual(json.loads((self.root/'live.json').read_bytes())['status'], 'locked')
            with self.assertRaises(SystemExit):
                resident.supervise()
            worker.assert_called_once()

    def test_os_blocks_files_network_processes_and_execution(self):
        try:
            ctypes.CDLL('libseccomp.so.2')
        except OSError:
            self.skipTest('libseccomp unavailable')
        for operation in ("open('/etc/hostname')", "socket.socket()", "os.fork()",
                          "os.execv('/bin/true', ['/bin/true'])"):
            with self.subTest(operation=operation):
                program = ('import os,socket; from pattern_lab.isolation import confine; '
                           'confine(); ' + operation)
                child = subprocess.run([sys.executable, '-B', '-c', program], timeout=5)
                self.assertEqual(child.returncode, -signal.SIGSYS)


class StorageLimits(unittest.TestCase):
    def test_streamed_sqlite_round_trip(self):
        from pattern_lab.checkpoint_pages import send_database, load_database
        source, restored = sqlite3.connect(':memory:'), sqlite3.connect(':memory:')
        self.addCleanup(source.close)
        self.addCleanup(restored.close)
        if not source.execute("SELECT sqlite_compileoption_used('ENABLE_DBPAGE_VTAB')").fetchone()[0]:
            self.skipTest('Requires the SQLite build in the resident container')
        source.executescript('CREATE TABLE entries(data BLOB); INSERT INTO entries VALUES(randomblob(1500000));')
        with patch('pattern_lab.checkpoint_pages.SMALL_IMAGE', 1):
            frame = io.BytesIO()
            send_database(source,frame)
            frame.seek(0)
            load_database(restored,frame)
        self.assertFalse(frame.read())
        self.assertEqual(source.execute('SELECT * FROM entries').fetchone(),
                         restored.execute('SELECT * FROM entries').fetchone())

    def test_sqlite_uses_restored_page_size_to_enforce_frame_limit(self):
        from pattern_lab.resident_worker import configure_database
        from pattern_lab.isolation import MAX_MEMORY
        self.assertGreater(MAX_MEMORY, 128 * 1024**2)
        for page in (1024, 4096, 8192):
            with self.subTest(page=page), sqlite3.connect(':memory:') as db:
                self.addCleanup(db.close)
                db.execute(f'PRAGMA page_size={page}')
                db.execute('CREATE TABLE example (id INTEGER PRIMARY KEY)')
                configure_database(db)
                self.assertEqual(db.execute('PRAGMA max_page_count').fetchone()[0] * page, MAX_MEMORY)

    def test_archive_accepts_larger_images_and_rejects_overflow(self):
        from ops.lineage import inspect
        from pattern_lab.isolation import MAX_MEMORY, send, send_length
        self.assertEqual(MAX_MEMORY, 5 * 1024**3)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'sparse.kev'
            for size in (129 * 1024**2, 0xfffffffe, 0xffffffff, 2**32, MAX_MEMORY, MAX_MEMORY + 1):
                with path.open('wb') as out:
                    send(out, b'{"version":1}')
                    send_length(out, size)
                    start = out.tell()
                    out.write(b'SQLite format 3\0')
                    out.truncate(start + size)
                if size <= MAX_MEMORY:
                    self.assertEqual(inspect(path)['version'], 1)
                else:
                    with self.assertRaises(ValueError):
                        inspect(path)
