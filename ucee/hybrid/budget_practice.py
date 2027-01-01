"""Extra practice for comparing uncertain methods under a resource budget.

Use new episodes and record one uniformly selected action per decision.
The learner gets no labels, menu identifiers, evaluator utility or future data.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import gzip
import json
from pathlib import Path
from random import Random
from nextlab.exercises import cache, deadlines, stopping

BATCHES = tuple(range(941601,941613))


def batch(seed):
    if seed not in BATCHES:
        raise ValueError('Not a budget practice batch')
    rng = Random(seed)
    for i in range(3000):
        draw = rng.choice((cache,deadlines,stopping))
        trial = draw(Random(rng.getrandbits(64)),rng.random()<.5)
        ledger = list(trial.ledger)
        rng.shuffle(ledger)
        choice = rng.randrange(len(ledger))
        action = ledger[choice][2]
        menu = [[work,[float(f'{x:.9g}') for x in vector]] for _,work,_,vector in ledger]
        yield menu,choice,int(action in trial.expected)


def save(args):
    folder,seed = args
    with gzip.open(folder/f'budget-{seed}.json.gz','xt') as out:
        json.dump(list(batch(seed)),out,separators=(',',':'),allow_nan=False)
    return seed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    args = parser.parse_args()
    with ProcessPoolExecutor(max_workers=3) as pool:
        for seed in pool.map(save,((args.folder,s) for s in BATCHES)):
            print('Completed practice batch',seed,flush=True)


if __name__=='__main__':
    main()
