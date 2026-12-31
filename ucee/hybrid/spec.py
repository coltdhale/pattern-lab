"""Contract and regression checks for the isolated planner integration."""
from importlib.util import find_spec
import random
from unittest import TestCase, IsolatedAsyncioTestCase

from nextlab.model import GAS, OPS
from nextlab.synthesis import execute
from .adviser import Adviser, Memory
from .resident import Replica
from .rules import champion, discover, reverse_step
from .worlds import world, SEEDS


class ProgramTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = champion()

    def test_reserved_grader_not_present(self):
        self.assertIsNone(find_spec('nextlab.reserved'))
        self.assertIsNone(find_spec('nextlab.qualification'))

    def test_inverse_on_every_input_width(self):
        rng = random.Random(34832)
        for n in range(1, 33):
            x = tuple(rng.randrange(11) for _ in range(n))
            for op in OPS:
                self.assertEqual(reverse_step(op, execute(op, x)), x)
                self.assertEqual(execute(op, reverse_step(op, x)), x)

    def test_composition_transfers_to_a_new_length(self):
        inputs = ((6, 4, 3, 8), (0, 1, 3, 0), (1, 3, 0, 6, 9))
        examples = tuple((x, execute('DLIS', x)) for x in inputs)
        ranked, pool, attempts, work, budget = discover(self.c, examples[:2], examples[2:], False)
        novel = (3, 2, 6, 8, 1, 2, 5, 9, 0)
        self.assertEqual(execute(ranked[0], novel), execute('DLIS', novel))
        self.assertLessEqual(attempts, GAS)
        self.assertLessEqual(work, budget)
        for code in pool:
            self.assertTrue(all(execute(code, x) == y for x, y in examples))

    def test_conflicting_evidence_produces_abstention(self):
        x = (2, 3, 4, 5)
        ranked, *_ = discover(self.c, ((x, x),), ((x, x[::-1]),), False)
        self.assertEqual(ranked, [])

    def test_diverse_solutions_must_differ_on_other_inputs(self):
        x = (1, 1, 5, 5)
        examples = ((x, execute('C', x)),)
        choices, *_ = discover(self.c, examples, examples, True)
        self.assertGreater(len({execute(w, (9, 2, 5, 4, 6)) for w in choices[:6]}), 1)

    def test_rejected_action_never_becomes_a_success(self):
        memory = Memory(self.c, infer_failures=True)
        x = (3, 2, 5, 7)
        memory.learn(x, x[::-1], False)
        self.assertFalse(memory.archive)
        self.assertFalse(memory.hypotheses)
        probs, trust = memory.forecast(x, {'renamed': x[::-1], 'new': x})
        self.assertGreater(trust, 0)
        self.assertLess(probs['renamed'], probs['new'])

    def test_plain_never_calls_the_evolved_score(self):
        adviser = Adviser(None, 'plain')
        x = (0, 5, 3, 1)
        adviser.prepare(x, {'a': x, 'b': x[::-1]})
        scores = {a: dict(score=0., value=0., prior_error=None, state_visits=0) for a in ('a', 'b')}
        adviser.adjust(scores, 32)
        adviser.observe('b', True)
        self.assertIn('R', adviser.memory.hypotheses)

    def test_action_set_and_one_rating(self):
        x = (1, 4, 3)
        adviser = Adviser(self.c, 'rules')
        adviser.prepare(x, {'a': x, 'b': x[::-1]})
        with self.assertRaises(ValueError):
            adviser.adjust({'invented': {}}, 32)
        with self.assertRaises(ValueError):
            adviser.observe('invented', False)
        adviser.observe('a', False)
        with self.assertRaises(ValueError):
            adviser.observe('a', True)

    def test_disagreement_can_lower_or_raise_reliance(self):
        x = (2, 4, 3)
        for local, joint, direction in [(1, 0, -1), (0, 1, 1)]:
            adviser = Adviser(self.c, 'adaptive')
            adviser.prepare(x, {'a': x})
            adviser.predictions['a'] = (local, joint)
            adviser.observe('a', True)
            self.assertGreater(direction*adviser.log_odds, 0)

    def test_bounded_evidence_and_no_forgetting_on_first_contradiction(self):
        memory = Memory(self.c, infer_failures=True)
        for i in range(8):
            x = (i, 1, 3, 5, 8)
            memory.learn(x, x[::-1], True)
        self.assertIn('R', memory.archive)
        memory.learn(x, x[::-1], False)
        self.assertFalse(memory.hypotheses)
        self.assertEqual(memory.changes, 1)
        self.assertIn('R', memory.archive)
        self.assertLessEqual(len(memory.episodes), 6)

    def test_world_generation_uses_no_agent_state(self):
        for seed in SEEDS:
            trials = list(world(seed))
            self.assertEqual(len(trials), 48)
            self.assertEqual(trials, list(world(seed)))
            self.assertTrue(all(list(menu.values()).count(goal) == 1 for _, _, menu, goal in trials))


class ReplicaTests(IsolatedAsyncioTestCase):
    async def test_shadow_does_not_change_decisions(self):
        c = champion()
        choices = []
        for mode in ('native', 'shadow'):
            actions = []
            async with Replica(c, mode, SEEDS[0]) as kev:
                for _, x, options, target in list(world(SEEDS[0]))[:8]:
                    a = await kev.choose(x, options)
                    if mode == 'shadow':
                        self.assertIsNotNone(kev.adviser.trace)
                    await kev.rate(options[a] == target)
                    actions.append(a)
                    with self.assertRaises(ValueError):
                        await kev.rate(True)
            choices.append(actions)
        self.assertEqual(*choices)
