"""Quick development diagnostic. Full acceptance requires the 644-ID Student panel."""
import argparse
from contextlib import ExitStack, closing
import json
from pathlib import Path
from random import Random
import sqlite3

from pattern_lab.offers import OfferLearner
from nextlab.exercises import cache, deadlines, stopping


def evaluate(models, trials=320, seed=401157):
    rng = Random(seed)
    with ExitStack() as stack:
        policies = {}
        for name,model in models.items():
            # One temporary store per policy. No identity, outcome history or
            # scenario information crosses into choose().
            policy = OfferLearner(stack.enter_context(closing(sqlite3.connect(':memory:'))))
            policy.install(model)
            policies[name] = policy
        report = {}
        for generator in (cache,deadlines,stopping):
            result = report[generator.__name__] = {}
            for i in range(trials):
                case = generator(Random(rng.getrandbits(64)),bool(i%2))
                ledger = list(case.ledger)
                rng.shuffle(ledger)
                offers = {j:(work,[float(f'{x:.9g}') for x in vector])
                          for j,(_,work,_,vector) in enumerate(ledger)}
                order = rng.getrandbits(64)
                for name,policy in policies.items():
                    stats = result.setdefault(name,dict(correct=0,trials=0,work=0))
                    action = policy.choose(offers,{a:{} for a in offers},Random(order))
                    _,work,label,_ = ledger[action]
                    stats['correct'] += int(label in case.expected)
                    stats['trials'] += 1
                    stats['work'] += work
        return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('models',type=Path,nargs='+')
    parser.add_argument('--seed',type=int,default=401157)
    parser.add_argument('--trials',type=int,default=320)
    args = parser.parse_args()
    models = {path.stem:json.loads(path.read_text()) for path in args.models}
    print(json.dumps(evaluate(models,args.trials,args.seed),indent=2))


if __name__=='__main__':
    main()
