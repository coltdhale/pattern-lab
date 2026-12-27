import unittest

from ops.audit_resident import audit
from ops.return_report import summarize, STAGES
from pattern_lab.playground import create


class Audit(unittest.TestCase):
    def test_counts_only_resolved_requests_and_prior_sightings(self):
        def row(action, item, sensors, effect, result=None):
            return dict(topic='Playground', action=action, effect=effect, success=result,
                        observation=dict(symbols=['here/'+item], sensors=sensors))
        state = create()
        view = [0, 0]
        start = row('request','empty',view,['requested','Ada','bell'])
        events = [row('wait', 'bell', [1/7, 4/5], None), start,
                  row('trade', 'empty', view, ['exchange'], False), start]
        report = audit(events, state)
        self.assertEqual(report['pending'], 1)
        self.assertEqual(report['requests_started_and_ended']['far'],
                         dict(requests=1, reached=0, entered=0, wrong=1, expired=0,
                              delivered=0, known=1, median_age=1))

    def test_report_rejects_disagreement_with_the_saved_journal(self):
        case = dict.fromkeys(STAGES, True)
        case.update(kind='far', steps=5, feasible_steps=4, first_progress=True, wrong_exchange=False)
        report = dict(probes=dict(cases=[case], deadline=48, totals=dict(far=dict(case, assigned=1))))
        labels = [('x', True, 5)]
        self.assertEqual(summarize(report, labels)['far/x']['stages'], [1]*5)
        for invalid in ([], [('x',False,5)], [('x',True,6)]):
            with self.assertRaises(ValueError):
                summarize(report, invalid)


class VirtualClock(unittest.TestCase):
    def test_timing_lesson_spends_exact_simulated_delay(self):
        from unittest.mock import Mock, patch
        from pattern_lab.resident import Residence
        session = object.__new__(Residence)
        session.state = {}
        session.active = Mock(return_value=7.)
        session.observe = Mock(return_value=dict(timing=dict(gap=1.35, expected=None)))
        session.publish = Mock()
        session.wait = Mock()
        session.stopping = False
        rng = Mock()
        rng.choice.return_value = 1.35
        with patch('pattern_lab.resident.time.monotonic', side_effect=[0., 1.2]):
            session.pulse(rng)
        self.assertEqual(session.wait.call_args_list[0].args, (1.35,))
