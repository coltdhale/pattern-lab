"""Controlled held-out pair benchmark. The evaluator retains identities and labels."""
import argparse
from pattern_lab.transfer import GroundedDescriptions
import json
import random

GLYPHS = (
    ('#..', '###', '#..'), ('..#', '###', '..#'),
    ('###', '.#.', '.#.'), ('.#.', '.#.', '###'),
    ('##.', '.#.', '.##'), ('.##', '.#.', '##.'),
    ('#.#', '###', '#.#'), ('###', '#.#', '###'),
)
WORDS = ('mip', 'zav', 'tor', 'lek', 'bup', 'fis', 'dak', 'nog')
SPLITS = {'ordered': ((4, 5, 6, 7), (1,), (2, 3)),
          'strict': ((2, 3, 5, 6), (4,), (1, 7))}


def pairs(seed, kind):
    rng = random.Random(seed)
    cycle = list(range(8))
    rng.shuffle(cycle)
    return [tuple((cycle[i], cycle[(i + d) % 8]) for i in range(8) for d in offsets)
            for offsets in SPLITS[kind]]


def render(pair, rng):
    """Render two glyphs with random padding and spacing, without labels."""
    top, left, gap = rng.randrange(3), rng.randrange(3), rng.randrange(1, 4)
    rows = ['.' * (left + 6 + gap)] * top
    rows += ['.' * left + GLYPHS[pair[0]][i] + '.' * gap + GLYPHS[pair[1]][i]
             for i in range(3)]
    return '\n'.join(rows)


def run(seed, kind):
    rng = random.Random(seed)
    words = list(WORDS)
    rng.shuffle(words)
    train, validation, test = pairs(seed, kind)
    # The learner sees singleton demonstrations and ordinary paired captions.
    learner = GroundedDescriptions()
    for identity in range(8):
        for _ in range(20):
            learner.observe('\n'.join(GLYPHS[identity]), words[identity])
    lookup = {}
    for pair in train:
        caption = ' '.join(words[i] for i in pair)
        for _ in range(40):
            image = render(pair, rng)
            lookup[image] = caption
            learner.observe(image, caption)
    correct = 0
    learner_correct = 0
    ablated_correct = 0
    example = None
    for pair in test:
        expected = ' '.join(words[i] for i in pair)
        for _ in range(20):
            image = render(pair, rng)
            predicted = lookup.get(image)
            correct += predicted == expected
            learner_correct += learner.predict(image) == expected
            disabled = next(iter(learner.links))
            ablated_correct += learner.predict(image, disabled={disabled}) == expected
            if example is None and predicted != expected:
                example = {'image': image, 'expected': expected, 'predicted': predicted}
    return {'seed': seed, 'split': kind, 'train_pairs': len(train),
            'validation_pairs': len(validation), 'test_pairs': len(test),
            'correct': correct, 'grounded_correct': learner_correct,
            'grounded_disabled_correct': ablated_correct,
            'total': len(test) * 20, 'first_failure': example}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seed', type=int, default=0)
    parser.add_argument('--split', choices=SPLITS, default='strict')
    args = parser.parse_args()
    print(json.dumps(run(args.seed, args.split), indent=2))


if __name__ == '__main__':
    main()
