import sqlite3
import unittest
from pattern_lab.associations import Associations

class AssociationExperiment(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.lab = Associations(self.db)
    def test_training_generalizes_to_new_positions_and_does_not_learn_from_prediction(self):
        for image in ['#..\n...\n...', '...\n.#.\n...', '...\n...\n..#']:
            self.lab.train(image, 'dot')
        for image in ['###\n...\n...', '...\n###\n...', '...\n...\n###']:
            self.lab.train(image, 'line')
        before = self.db.execute('SELECT COUNT(*) FROM paired_examples').fetchone()[0]
        self.assertEqual(self.lab.predict('..#\n...\n...')['predictions'][0]['word'], 'dot')
        self.assertEqual(self.lab.predict('...\n###\n...')['predictions'][0]['word'], 'line')
        self.assertEqual(before, self.db.execute('SELECT COUNT(*) FROM paired_examples').fetchone()[0])
    def test_common_word_has_no_positive_evidence(self):
        for _ in range(3):
            self.lab.train('#..\n...\n...', 'shape dot')
            self.lab.train('###\n...\n...', 'shape line')
        words = [p['word'] for p in self.lab.predict('#..\n...\n...')['predictions']]
        self.assertIn('dot', words)
        self.assertNotIn('shape', words)
    def test_training_counts_examples_not_repeated_words(self):
        self.lab.train('#', 'dot dot dot')
        self.assertEqual(self.db.execute('SELECT count FROM word_counts WHERE word=?', ('dot',)).fetchone()[0], 1)
    def test_untrained_and_empty_features(self):
        self.assertEqual(self.lab.predict('...\n...\n...')['predictions'], [])
        with self.assertRaises(ValueError): self.lab.train('...\n...\n...', 'empty')

if __name__ == '__main__': unittest.main()
