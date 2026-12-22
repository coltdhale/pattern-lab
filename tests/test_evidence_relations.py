from collections import deque
from unittest import TestCase

from pattern_lab.continual_relations import EvidenceRelations
from pattern_lab.relation_graph import Definition
from pattern_lab.relations import Value


class EvidenceTests(TestCase):
    def test_disagreement_causes_different_horizons_to_choose_different_rules(self):
        agent = EvidenceRelations(['x','y'], history_limit=8)
        for name, op in [('r1','add'), ('r2','subtract')]:
            agent.graph.add(Definition(name, op, (('input','x'), ('input','y'))))
        agent.errors = deque([{'r1':-1,'r2':1}]*7 + [{'r1':1,'r2':-1}], maxlen=8)
        choices = agent._choices()
        self.assertEqual(choices[1], 'r2')
        self.assertEqual(choices[8], 'r1')

    def test_pending_forecasts_and_recalled_rule_do_not_cancel_search(self):
        agent = EvidenceRelations(['x','y'])
        inputs = {p: Value('scalar','items','',i) for i,p in enumerate(['x','y'],1)}
        agent.graph.add(Definition('r1', 'add', (('input','x'), ('input','y'))))
        agent.issue(inputs)
        agent.resolve(Value('scalar','items','',3))
        self.assertEqual(agent.active,'r1')
        search = agent.search
        agent.issue(inputs)
        with self.assertRaises(ValueError):
            agent.issue(inputs)
        with self.assertRaises(ValueError):
            agent.resolve(Value('symbol','','','bad'))
        agent.resolve(Value('scalar','items','',3))
        self.assertIs(search,agent.search)
        self.assertEqual(search.seen,2)
