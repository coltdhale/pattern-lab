"""Run a small held-out shape/word association experiment in memory."""
import sqlite3
from pattern_lab.associations import Associations

lab = Associations(sqlite3.connect(':memory:'))
training = [
    ('#..\n...\n...', 'dot'), ('...\n.#.\n...', 'dot'), ('...\n...\n..#', 'dot'),
    ('###\n...\n...', 'line'), ('...\n###\n...', 'line'), ('...\n...\n###', 'line'),
]
for image, word in training:
    lab.train(image, word)
held_out = [('..#\n...\n...', 'dot'), ('...\n#..\n...', 'dot'), ('####\n....\n....\n....', 'line')]
correct = 0
for image, expected in held_out:
    predictions = lab.predict(image)['predictions']
    actual = predictions[0]['word'] if predictions else None
    correct += actual == expected
    print(f'expected={expected} predicted={actual} evidence={predictions[:1]}')
print(f'accuracy={correct}/{len(held_out)} (tiny synthetic example)')
