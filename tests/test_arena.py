import asyncio
import json
import sqlite3
import unittest

from examples.compare_room_runs import compare, ROOMS
from pattern_lab.arena import simulate


class ArenaTests(unittest.TestCase):
    def test_trace_comparison_matches_openings_and_counts_whole_rotations(self):
        rows = [dict(number=i+1, challenge=ROOMS[i//12 % 5], width=5, image='scene',
                     target=0, actions=['a', 'b'], success=True,
                     steps=[dict(before=2, cue='signal', action='a')]) for i in range(61)]
        before = list(map(json.dumps, rows))
        for row in rows[:3]:
            row['success'] = False
        after = list(map(json.dumps, rows))
        result = compare(before, after)
        self.assertEqual(result['rotations'], 1)
        self.assertEqual(result['rotations_passed'], dict(before=1, after=0))
        self.assertEqual(result['rooms']['Choice']['after']['wins'], 10)
        with self.assertRaises(ValueError):
            compare(before, after[:-1])
        with self.assertRaises(ValueError):
            compare(before, after, episodes=62)
        rows[-1]['target'] = 1
        with self.assertRaises(ValueError):
            compare(before, map(json.dumps, rows))
        self.assertEqual(compare(before, map(json.dumps, rows), episodes=60)['episodes'], 60)

    def test_recorded_choice_results_match_viewer_target(self):
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        result = asyncio.run(simulate(db, ['Choice']))
        challenge = result['challenges'][0]
        self.assertEqual(len(challenge['episodes']), 12)
        self.assertEqual(result['passed'], challenge['wins'] >= 10)
        for episode in challenge['episodes']:
            action = episode['steps'][-1]['action']
            self.assertEqual(episode['success'], action == ('left', 'right')[episode['target']])
            self.assertEqual(episode['steps'][-1]['reward'], 1 if episode['success'] else -1)

    def test_incremental_outcomes_ignore_partial_writes(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from pattern_lab import arena
        from fastapi import HTTPException

        ident = '1' * 20
        with TemporaryDirectory() as folder, patch.object(arena, 'directory', Path(folder)):
            path = Path(folder) / (ident + '.jsonl')
            path.write_bytes(b'{"challenge":"Choice","success":true}\n{"challenge":')
            first = arena.outcomes(ident, 0)
            self.assertEqual(first['results'], {'Choice': [1]})
            with path.open('ab') as f:
                f.write(b'"Choice","success":false}\n')
            second = arena.outcomes(ident, first['offset'])
            self.assertEqual(second['results'], {'Choice': [0]})
            self.assertEqual(arena.outcomes(ident, second['offset'])['results'], {})
            with self.assertRaises(HTTPException):
                arena.outcomes(ident, 3)
