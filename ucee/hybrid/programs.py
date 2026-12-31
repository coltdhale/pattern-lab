"""Fresh combinatorial stress test outside the 644 vote. Freeze before scoring."""
import json
from random import Random
from nextlab.model import OPS
from nextlab.synthesis import discover as beam, execute, fit, signature
from .rules import champion, discover


def cases(seed, depth, count):
    rng = Random(seed)
    seen = set()
    for _ in range(count * 100):
        word = ''.join(rng.choices(OPS, k=depth))
        effect = signature(word)
        if effect in seen:
            continue
        seen.add(effect)
        def pairs(size, n):
            xs = [tuple(rng.randrange(11) for _ in range(size)) for _ in range(n)]
            return tuple((x, execute(word, x)) for x in xs)
        yield word, pairs(4, 3), pairs(5, 2), pairs(10, 5)
        if len(seen) == count:
            return
    raise RuntimeError('Insufficient distinct effects')


def run(c):
    rows = []
    for depth in (3, 4, 5):
        for word, train, valid, test in cases(8420900 + depth, depth, 100):
            row = dict(depth=depth, reference=word)
            for name, search in [('beam', beam), ('joined', discover)]:
                ranked, _, attempts, cost, budget = search(c, train, valid, False)
                choice = ranked[0] if ranked else None
                row[name] = dict(code=choice, ok=choice is not None and fit(choice, test) == 1,
                                 attempts=attempts, work=cost, budget=budget)
            rows.append(row)
    return rows


if __name__ == '__main__':
    c = champion()
    print(json.dumps(dict(candidate=c.identity, rows=run(c))))
