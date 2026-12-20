"""Held-out whole glyphs with a reward determined by two familiar visual parts."""
from collections import Counter, defaultdict
import json
import random
from pattern_lab.grounding import Grounding
from pattern_lab.grounded_outcome import outcome_step
from pattern_lab.hierarchy import Hierarchy


def trial(seed):
    rng = random.Random(seed)
    rows = ['#' + f'{i:03b}'.replace('0','.').replace('1','#') + '#' for i in range(8)]
    rng.shuffle(rows)
    graph = Grounding()
    hierarchy = Hierarchy(minimum=12, limit=128, seed=seed)
    # Experience with unrelated whole marks establishes all eight row IDs.
    for i, row in enumerate(rows):
        graph.teach('\n'.join([row]*3), str(i))
    def example(x, y, middle):
        return '\n'.join((rows[x], rows[middle], rows[2+y]))
    negate = rng.randrange(2)
    labels = defaultdict(Counter)
    for _ in range(128):
        conditions = [(x,y,m) for x in range(2) for y in range(2) for m in (4,5)]
        rng.shuffle(conditions)
        for x,y,m in conditions:
            image = example(x,y,m)
            label = x ^ y ^ negate
            outcome_step(graph, hierarchy, image, label)
            labels[image][label] += 1
    counts = Counter()
    for x in range(2):
        for y in range(2):
            for m in (6,7):
                image = example(x,y,m)
                label = x ^ y ^ negate
                full = outcome_step(graph,hierarchy,image)
                masked = outcome_step(graph,hierarchy,image,disabled=set(hierarchy.definitions))
                key = labels.get(image)
                flat = key.most_common(1)[0][0] if key else int(hierarchy.baseline[1]>=hierarchy.baseline[0])
                counts.update({'total':1, 'hierarchy':int(full['probability']>=.5)==label,
                               'masked':int(masked['probability']>=.5)==label, 'lookup':flat==label})
    return dict(seed=seed, counts=dict(counts), definitions=hierarchy.definitions)


if __name__ == '__main__':
    print(json.dumps([trial(s) for s in range(101,106)], indent=2))
