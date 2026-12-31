"""Search for reusable programs from examples. No task IDs or unseen answers."""
from collections import defaultdict
from pathlib import Path

from nextlab.model import Candidate, GAS, Generator
from nextlab.search import read, version
from nextlab.synthesis import execute, signature
from objective import Frame, Offer, terms


def champion():
    export = read(Path(__file__).with_name('champion.json'))
    c = Candidate.parse(export['candidate'])
    if c.identity != export['id'] or version() != export['version']:
        raise ValueError('Wrong formula or development suite')
    return c


def reverse_step(op, y):
    if op == 'L':
        return y[-1:] + y[:-1]
    if op == 'C':
        return tuple((v - 1) % 11 for v in y)
    if op == 'D':
        return (((y[0] - y[-1]) if len(y) > 1 else 6 * y[0]) % 11,) + y[1:]
    if op not in 'RSI' or len(op) != 1:
        raise ValueError('Unknown instruction')
    return execute(op, y)


def discover(candidate, train, validation, diverse):
    """Meet on every visible example. Retain behaviorally distinct explanations.

    Charge one attempt per extension and one for each complete join considered.
    Store all colliding prefixes because their behavior can differ on new inputs.
    """
    examples = train + validation
    if not 1 <= len(examples) <= 16 or any(
        not 1 <= len(x) == len(y) <= 32 or any(type(v) is not int or not 0 <= v < 11 for v in x+y)
        for x, y in examples
    ):
        raise ValueError('Invalid symbolic demonstrations')
    # Matched control uses the same primitive order, width and depth, without
    # either the discovered scoring expression or its reusable programs.
    gen = candidate.generator if candidate is not None else Generator(width=8, depth=5)
    start, end = zip(*examples)
    fronts = [[('', start)], [('', end)]]
    seen = [defaultdict(list), defaultdict(list)]
    seen[0][start].append('')
    seen[1][end].append('')
    attempts = work = 0
    budget = GAS * gen.depth * (len(examples) + 3)
    words = set()
    behaviors = set()
    pool = {}

    def consider(word):
        nonlocal attempts, work
        if not word or word in words or len(word) > gen.depth or attempts >= GAS:
            return
        words.add(word)
        attempts += 1
        work += 3 * len(word)
        effect = signature(word)
        if effect in behaviors:
            return
        behaviors.add(effect)
        # Verify a join with the forward interpreter, including any recalled macro.
        work += len(examples) * len(word)
        if any(execute(word, x) != y for x, y in examples):
            return
        if candidate is None:
            pool[word] = (1., 1., 0.)
            return
        item = Offer(word, len(word), error=0., bits=4*len(word), belief=1.,
                     loss=0., novelty=len(set(word))/len(gen.order),
                     reuse=float(any(m in word for m in gen.macros)), samples=len(examples),
                     cosine=1.)
        frame = Frame(256, 256, frozenset((word,)))
        vector = terms(item, frame, 0, True, 7) + (item.cosine, item.edge_cosine)
        pool[word] = (1., 1., candidate.score(vector))

    for macro in gen.macros:
        consider(macro)
    for level in range(gen.depth):
        side = level % 2
        layer = []
        for prefix, outputs in fronts[side]:
            if attempts >= GAS:
                break
            for op in gen.order:
                if attempts >= GAS:
                    break
                attempts += 1
                work += len(examples)
                if side:
                    values = tuple(reverse_step(op, y) for y in outputs)
                    word = op + prefix
                else:
                    values = tuple(execute(op, x) for x in outputs)
                    word = prefix + op
                layer.append((word, values))
                seen[side][values].append(word)
                for other in seen[1-side].get(values, ()):
                    if attempts >= GAS:
                        break
                    consider(other + word if side else word + other)
        fronts[side] = layer
        if attempts >= GAS or len(pool) >= (6 if diverse else gen.width):
            break
    if work > budget or attempts > GAS:
        raise ArithmeticError('Program search budget exceeded')
    ranked = sorted(pool, key=lambda k: (pool[k][2], len(k), k))
    return ranked, pool, attempts, work, budget
