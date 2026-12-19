import json
import unittest

from pattern_lab.temporal import TemporalStatistics


class TemporalTests(unittest.TestCase):
    def test_delayed_relation_and_restore(self):
        stats = TemporalStatistics()
        for _ in range(12):
            for frame in (['a'], ['noise'], ['b'], ['c'], ['noise'], ['d']):
                stats.observe('room', frame)
        restored = TemporalStatistics(json.loads(json.dumps(stats.snapshot())))
        restored.observe('room', ['a'])
        restored.observe('room', ['noise'])
        matches = restored.observe('room', ['b'])
        self.assertTrue(any(m['before'] == 'a' and m['after'] == 'b'
                            and m['lag'] == 2 for m in matches))

    def test_streams_do_not_form_cross_stream_pairs(self):
        stats = TemporalStatistics()
        for _ in range(12):
            stats.observe('one', ['a'])
            stats.observe('two', ['b'])
        self.assertFalse(any(left == 'a' and right == 'b'
                             for _, left, right in stats.joints))

    def test_bounds(self):
        stats = TemporalStatistics()
        for i in range(50):
            stats.observe(str(i), [str(j) for j in range(64)])
        self.assertEqual(len(stats.history), stats.max_streams)
        self.assertTrue(all(len(frame) <= stats.max_features
                            for frames in stats.history.values() for frame in frames))

    def test_promoted_detectors_compose_and_execute_after_confirmation(self):
        stats = TemporalStatistics()
        for _ in range(36):
            for episode in (('a', 'b', 'c'), ('d', 'e', 'f')):
                stats.reset_stream('room')
                for symbol in episode:
                    result = stats.observe_frame('room', [symbol])
                    self.assertFalse(set(result['promoted']) & set(result['active']))
        signature = frozenset({(-2, 'a'), (-1, 'b'), (0, 'c')})
        name = next(name for name, leaves in stats.signatures.items() if leaves == signature)
        self.assertEqual(len(set(stats.signatures.values())), len(stats.rules))
        restored = TemporalStatistics(json.loads(json.dumps(stats.snapshot())))
        restored.reset_stream('test')
        before = restored.snapshot()
        for symbol in 'abc':
            result = restored.observe_frame('test', [symbol], learn=False)
        self.assertIn(name, result['active'])
        after = restored.snapshot()
        for field in ('rules', 'trials', 'joints', 'context_joints', 'probation', 'steps', 'stats'):
            self.assertEqual(before[field], after[field])
        restored.reset_stream('test')
        for symbol in 'abc':
            result = restored.observe_frame('test', [symbol], learn=False,
                                            disabled=frozenset(restored.rules))
        self.assertNotIn(name, result['active'])

    def test_archived_definition_requires_fresh_confirmation(self):
        stats = TemporalStatistics()
        stats.stale_after = 20
        for _ in range(16):
            for left, right in (('a', 'b'), ('c', 'd')):
                stats.reset_stream('room')
                stats.observe_frame('room', [left])
                stats.observe_frame('room', [right])
        name = next(name for name, rule in stats.rules.items()
                    if rule.key == (1, 'a', 'b'))
        for _ in range(25):
            stats.observe_frame('unrelated', ['noise'])
        self.assertIn(name, stats.archived)
        self.assertNotIn(name, stats.rules)
        restored = TemporalStatistics(json.loads(json.dumps(stats.snapshot())))
        restored.reset_stream('room')
        restored.observe_frame('room', ['a'])
        result = restored.observe_frame('room', ['b'])
        self.assertNotIn(name, result['active'])
        for _ in range(30):
            for left, right in (('a', 'b'), ('c', 'd')):
                restored.reset_stream('room')
                restored.observe_frame('room', [left])
                restored.observe_frame('room', [right])
        self.assertIn(name, restored.rules)
        self.assertNotIn(name, restored.archived)
        self.assertGreater(restored.stats['restored'], 0)

    def test_no_promotion_for_single_channel_coincidence(self):
        stats = TemporalStatistics()
        for _ in range(20):
            for a, b in (('a', 'b'), ('a', 'd'), ('c', 'b'), ('c', 'd')):
                stats.reset_stream('room')
                stats.observe_frame('room', ['text:' + a])
                stats.observe_frame('room', ['vision:' + b])
        self.assertFalse(stats.rules)

    def test_comparable_channels_exclude_unrelated_observations(self):
        stats = TemporalStatistics()
        for _ in range(12):
            for cue, mark in (('a', 'b'), ('c', 'd')):
                stats.reset_stream('room')
                stats.observe_frame('room', ['text:' + cue])
                stats.observe_frame('room', ['sensor:noise'])
                stats.observe_frame('room', ['vision:' + mark])
        joint, before, after, total = stats._counts((2, 'text:a', 'vision:b'))
        self.assertEqual((joint, before, after, total), (12, 12, 12, 24))
        self.assertTrue(any(rule.key == (2, 'text:a', 'vision:b') for rule in stats.rules.values()))

    def test_legacy_generic_evidence_is_not_reused_as_comparable_support(self):
        old = {
            'history': [['room', [['text:a']]]],
            'opportunities': [[1, 20]],
            'before': [[[1, 'text:a'], 10]],
            'after': [[[1, 'vision:b'], 10]],
            'joints': [[[1, 'text:a', 'vision:b'], 10]],
        }
        stats = TemporalStatistics(old)
        result = stats.observe_frame('room', ['vision:b'])
        self.assertEqual(result['matches'][0]['basis'], 'all_sampled_frames')
        self.assertEqual(stats.context_joints[1, 'text:a', 'vision:b'], 0)
        self.assertEqual(stats.probation[1, 'text:a', 'vision:b'], 1)
        self.assertFalse(stats.trials)

    def test_archived_dependencies_remain_valid(self):
        stats = TemporalStatistics()
        stats.max_archive = 3
        stats.stale_after = 40
        for _ in range(36):
            for episode in (('a', 'b', 'c'), ('d', 'e', 'f')):
                stats.reset_stream('room')
                for symbol in episode:
                    stats.observe_frame('room', [symbol])
        self.assertTrue(any(len(leaves) == 3 for leaves in stats.signatures.values()))
        for _ in range(45):
            stats.reset_stream('noise')
            stats.observe_frame('noise', ['noise'])
        self.assertFalse(stats.rules)
        self.assertLessEqual(len(stats.archived), stats.max_archive)
        self.assertGreater(stats.stats['forgotten'], 0)
        for record in stats.archived.values():
            for part in ('before', 'after'):
                name = record['definition'][part]
                if name.startswith('temporal:'):
                    self.assertIn(name, stats.archived)

    def test_pair_and_feature_budgets_under_novel_inputs(self):
        stats = TemporalStatistics()
        stats.max_stats_ids = 32
        stats.max_pairs = 64
        for i in range(100):
            stats.observe_frame('room', [f'input:{i}:{j}' for j in range(16)])
        self.assertLessEqual(len(stats.known_ids), stats.max_stats_ids)
        self.assertLessEqual(len(stats.joints), stats.max_pairs)
        self.assertLessEqual(len(stats.context_joints), stats.max_pairs)
        self.assertGreater(stats.stats['feature_limit_skips'], 0)
        self.assertLessEqual(len(stats.probation), stats.max_probation)
        self.assertEqual(stats.stats['pair_evictions'], 0)
        self.assertGreater(stats.stats['proposal_budget_skips'], 0)

    def test_recurrence_can_displace_a_weak_pair(self):
        stats = TemporalStatistics()
        stats.max_pairs = 1
        for _ in range(2):
            stats.reset_stream('room')
            stats.observe_frame('room', ['a'])
            stats.observe_frame('room', ['b'])
        old = (1, 'a', 'b')
        new = (1, 'c', 'd')
        self.assertEqual(stats.context_joints[old], 2)
        stats.reset_stream('room')
        stats.observe_frame('room', ['c'])
        stats.observe_frame('room', ['d'])
        restored = TemporalStatistics(json.loads(json.dumps(stats.snapshot())))
        restored.max_pairs = 1
        for _ in range(2):
            restored.reset_stream('room')
            restored.observe_frame('room', ['c'])
            restored.observe_frame('room', ['d'])
        self.assertNotIn(old, restored.context_joints)
        self.assertEqual(restored.context_joints[new], 3)
        self.assertEqual(len(restored.context_joints), 1)
        self.assertEqual(restored.stats['pair_evictions'], 2)
