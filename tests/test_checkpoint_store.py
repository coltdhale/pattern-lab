"""Atomic snapshot rotation and opaque byte-for-byte recovery."""
import os
from pathlib import Path
import random
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

if sys.platform == 'linux':
    from pattern_lab import resident


@unittest.skipUnless(sys.platform == 'linux', 'Linux supervisor')
class CheckpointStore(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        home = patch.object(resident, 'HOME', self.root)
        home.start()
        self.addCleanup(home.stop)

    def verify(self, name, expected):
        with (self.root/name).open('rb') as source:
            self.assertEqual(resident.read_checkpoint(source), expected)
            self.assertEqual(source.read(), b'')

    def test_write_only_changes_and_preserve_two_independent_snapshots(self):
        content = bytearray(random.Random(12).randbytes(256 * 1024))
        prior = None
        for i in range(9):
            state = dict(version=1, mark='v'*(i*19))
            content[4512+i] ^= 128
            if i == 5:
                del content[-32767:]
            elif i == 6:
                content.extend(b'new' * 10000)
            record = state, bytes(content)
            metrics = {}
            resident.checkpoint(*record, incremental=True, metrics=metrics)
            if i == 3:
                self.assertTrue(metrics['reused'])
                # One metadata block, one payload block and both lengths.
                self.assertEqual(metrics['written'], 2*4096 + 8)
            self.verify('current.kev', record)
            if prior:
                self.verify('previous.kev', prior)
            prior = record

    def test_an_interruption_or_shared_inode_cannot_mutate_recovery_files(self):
        state = dict(version=1)
        for value in (b'first', b'second', b'last'):
            resident.checkpoint(state, value, incremental=True)
        # Simulate a crash between linking the previous and renaming it.
        (self.root/'retired').unlink()
        os.link(self.root/'previous.kev', self.root/'retired')
        class Incomplete:
            def save_to(self, sink):
                sink.write(b'incomplete')
                raise OSError('failed mid-transfer')
        with self.assertRaises(OSError):
            resident.checkpoint(state, Incomplete(), incremental=True)
        self.verify('previous.kev', (state, b'second'))
        self.verify('current.kev', (state, b'last'))
        self.assertFalse((self.root/'staging').exists())
        resident.checkpoint(state, b'new', incremental=True)
        self.verify('previous.kev', (state, b'last'))
        self.verify('current.kev', (state, b'new'))

    def test_change_in_alignment_and_legacy_headers(self):
        state = dict(version=1)
        value = bytes(128*1024)
        resident.checkpoint(state, value)
        for i in (1, 2, 100, 50, 3, 5, 100):
            item = dict(state, details='A'*(i*4096))
            resident.checkpoint(item, value, incremental=True)
            self.verify('current.kev', (item, value))
            self.verify('previous.kev', (state, value))
            state = item
