"""Paired development replay. Only swap the generator inside this one-off process."""
from collections import Counter
import json
from unittest.mock import patch

from checks import catalog
from nextlab import synthesis
from nextlab.grading import PRIMARY, Summary, compile_panel
from nextlab.search import version
from .rules import champion, discover

SHIFT = (57102411, 57102412, 57102413)


def paired(candidate, seeds):
    rows = catalog()
    current, joined = Summary(candidate), Summary(candidate)
    failures = Counter()
    original = synthesis.discover

    def trace(c, train, validation, diverse):
        result = original(c, train, validation, diverse)
        ranked, pool, *_ = result
        if not diverse:
            failures['single'] += 1
            if not any(a == b == 1 for a, b, _ in pool.values()):
                failures['noPerfectProposal'] += 1
            elif min(pool[ranked[0]][:2]) < 1:
                failures['discardedPerfectProposal'] += 1
        return result

    for seed in seeds:
        for key, axis, hard, trials in compile_panel(rows, seed):
            # Both use the existing blind grader, catalog and non-program trials.
            # The two generators receive only training and validation pairs.
            with patch.object(synthesis, 'discover', trace):
                current.record(seed, key, axis, hard, trials, False, None)
            with patch.object(synthesis, 'discover', discover):
                joined.record(seed, key, axis, hard, trials, False, None)
    a, b = (arm.finish(rows, seeds, False) for arm in (current, joined))
    if a['hard'] != b['hard']:
        raise ArithmeticError('Hard constraints differ')
    return dict(seeds=seeds, original=a, joined=b, originalSearch=failures,
                gained=sorted(set(a['failed'])-set(b['failed'])),
                lost=sorted(set(b['failed'])-set(a['failed'])))


if __name__ == '__main__':
    import sys
    c = champion()
    if sys.argv[1:] == ['repeat']:
        # Include the archived G155 diagnostic and two further disjoint triplets.
        panels = {str(start): paired(c, tuple(range(start, start+3)))
                  for start in (30000465, 63370110, 63370113)}
    elif not sys.argv[1:]:
        panels = dict(primary=paired(c, PRIMARY), shifted=paired(c, SHIFT))
    else:
        raise SystemExit('Expected panel or panel repeat')
    print(json.dumps(dict(candidate=c.identity, suite=version(), **panels), sort_keys=True))
