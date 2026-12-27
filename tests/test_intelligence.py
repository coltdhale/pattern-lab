import unittest

from pattern_lab.intelligence_tasks import TASKS, RULES, problem, move_disk, PEGS


class Challenges(unittest.TestCase):
    def finish(self, game, actions):
        turn = next(game)
        for action in actions:
            self.assertIn(action, turn.actions)
            try:
                turn = game.send(action)
            except StopIteration as out:
                return out.value
        self.fail('Did not terminate')

    def test_reproducible(self):
        for task in TASKS:
            self.assertEqual(next(problem(task, 1, 0)), next(problem(task, 1, 0)))

    def test_hanoi(self):
        def moves(n, source, target):
            if n:
                other, = set(PEGS) - {source, target}
                yield from moves(n-1, source, other)
                yield source + '>' + target
                yield from moves(n-1, other, target)
        self.assertEqual(move_disk(['A','B'], 'B>A'), ['A','B'])
        for i in range(4):
            row = next(problem('hanoi', 41, i)).inputs['symbols']
            result = self.finish(problem('hanoi', 41, i), moves(i+3, row[-1], row[2]))
            self.assertTrue(result['success'])
            self.assertEqual(result['attempts'], result['minimum_moves'])

    def test_kitchen_can_be_solved_from_inspections(self):
        game = problem('coffee', 5, 0)
        turn = next(game)
        for cupboard in 'ABCDE':
            turn = game.send('inspect ' + cupboard)
        locations = {row.split('=')[1]:row[0] for row in turn.inputs['symbols'] if '=' in row}
        for item, action in [('water','fill tank'), ('filter','fit filter'),
                             ('grounds','add grounds'), ('cup','place cup')]:
            game.send('take ' + locations[item])
            game.send(action)
        with self.assertRaises(StopIteration) as end:
            game.send('brew')
        self.assertTrue(end.exception.value['brewed'])

    def test_matrix_answer_is_unique_and_is_generated_by_both_bands(self):
        for seed in range(32):
            turn = next(problem('matrices', seed, 0))
            rows = turn.inputs['image'].splitlines()
            self.assertEqual([len(r) for r in rows], [18]*14)
            self.assertNotIn('answer', turn.inputs)
            result = self.finish(problem('matrices', seed, 0), ['A'])
            choices = result['choices']
            self.assertEqual(len(set(choices)), 8)
            correct = choices[turn.actions.index(result['answer'])]
            for shift in (3, 0):
                vals = [(v >> shift) & 7 for v in result['tiles']]
                functions = [fn for fn in RULES.values()
                             if all(fn(vals[i], vals[i+1]) == vals[i+2] for i in (0, 3))]
                self.assertEqual(len(functions), 1)
                self.assertEqual(functions[0](*vals[6:]), (correct >> shift) & 7)

    def test_contrast_pair_and_human_judgment(self):
        name = next(problem('reference', 9, 0)).actions[0]
        self.assertFalse(self.finish(problem('reference', 9, 0), [name,name])['success'])
        game = problem('dialogue', 7, 0)
        with self.assertRaises(StopIteration) as end:
            for _ in range(5):
                self.assertFalse(next(game).actions)
        self.assertIsNone(end.exception.value['success'])
