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


class ProvisionalTests(TestCase):
    def exercise(self, corrupt):
        import random
        from pattern_lab.continual_relations import ProvisionalRelations

        rng = random.Random(4)
        agent = ProvisionalRelations(['x', 'y'])
        for step in range(40):
            x, y = rng.sample(range(1, 1000), 2)
            inputs = {port: Value('scalar', 'items', '', value)
                      for port, value in [('x', x), ('y', y)]}
            prediction = agent.issue(inputs)
            if step >= 8:
                self.assertEqual(prediction.data, x + y)
                self.assertFalse(agent.graph.definitions)
            offset = 1 if step in corrupt else 0
            agent.resolve(Value('scalar', 'items', '', x + y + offset))
        return agent

    def test_tentative_can_earn_storage_despite_some_bad_feedback(self):
        agent = self.exercise(range(14, 21))
        self.assertEqual(len(agent.graph.definitions), 1)

    def test_tentative_loses_storage_opportunity_on_later_feedback(self):
        agent = self.exercise(range(8, 40, 2))
        self.assertFalse(agent.graph.definitions)
        self.assertIsNone(agent.search.candidate)
