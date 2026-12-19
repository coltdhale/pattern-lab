"""Controlled multimodal recognition experiment with held-out noise."""
import random
from pattern_lab.development import DevelopmentLab


def run():
    rng = random.Random(42)
    lab = DevelopmentLab()
    visual = [[float(i == j) for i in range(4)] for j in range(4)]
    text = [[float((j + 1) & (1 << i) != 0) for i in range(4)] for j in range(4)]
    for _ in range(240):
        index = rng.randrange(4)
        lab.observe({'vision': visual[index], 'text': text[index]})
    correct = 0
    for _ in range(100):
        index = rng.randrange(4)
        noisy = [min(1, max(0, value + rng.uniform(-.04, .04))) for value in visual[index]]
        model = lab.encode('vision', noisy, learn=False)
        expected = lab.encode('text', text[index], learn=False)
        ranked = lab.associations(model, 'text')
        correct += bool(ranked and ranked[0][0] == expected)
    print(f'Held-out noisy recognition: {correct}/100; prototypes: {sum(map(len, lab.banks.values()))}; patterns: {len(lab.patterns)}')
    assert correct >= 95


if __name__ == '__main__':
    run()
