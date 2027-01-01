"""Select a bounded work penalty on new practice episodes only."""
import argparse
from itertools import product
import json
from pathlib import Path
from random import Random

from pattern_lab.offers import FIELDS, features, budget_inputs, correction, log_odds, surplus, validate
from nextlab.exercises import cache, deadlines, stopping


def candidates():
    for scale,rate,limit in product((.25,.5,.75,1.,1.25,1.5),
                                    (0.,1.,2.,4.,8.,12.,16.,24.,32.,48.,64.),(.25,.5,1.,2.)):
        if rate or limit==.25:
            yield dict(scale=scale,rate=rate,limit=limit)


def proposals(profile,menu):
    fee = FIELDS.index('cost')
    floor = min(v[fee] for _,v in menu)
    for j,option in enumerate(menu):
        others = menu[:j]+menu[j+1:]
        inputs = features('calibrated',option[1],[v for _,v in others])
        x = budget_inputs(option,others)
        delta = sum(correction(t,x) for t in profile['budget']['trees'])
        yield log_odds(profile,inputs),delta,option[1][fee]-floor,option[0]


def choose(rows,policy):
    return max(range(len(rows)),key=lambda i:(surplus(*rows[i][:3],policy),-rows[i][3]))


def search(profile,count=3600):
    # Use a disjoint practice draw for model selection. Only after committing
    # to each policy's action ask the simulator for the corresponding result.
    validate(profile)
    rng = Random(945501)
    base = dict(scale=0.,rate=0.,limit=0.)
    policies = [base,*candidates()]
    correct,work = [0]*len(policies), [0]*len(policies)
    for i in range(count):
        task = rng.choice((cache,deadlines,stopping))
        trial = task(Random(rng.getrandbits(64)),rng.random()<.5)
        ledger = list(trial.ledger)
        rng.shuffle(ledger)
        menu = [(w,[float(f'{x:.9g}') for x in v]) for _,w,_,v in ledger]
        rows = list(proposals(profile,menu))
        for k,policy in enumerate(policies):
            selected = choose(rows,policy)
            work[k] += rows[selected][3]
            correct[k] += int(ledger[selected][2] in trial.expected)
    eligible = [k for k in range(len(policies)) if work[k]<=work[0]]
    winner = max(eligible,key=lambda k:(correct[k],-work[k]))
    report = dict(trials=count,proposals=len(policies),feasible=len(eligible),policy=policies[winner],
                  before=[correct[0],work[0]],after=[correct[winner],work[winner]])
    return dict(profile,budget=dict(profile['budget'],policy=policies[winner])),report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('profile',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--information',action='store_true',
                        help='Apply the information discount to the selected policy')
    args = parser.parse_args()
    result,report = search(json.loads(args.profile.read_text()))
    if args.information:
        result['budget']['policy']['information'] = True
    validate(result)
    with args.output.open('x') as f:
        json.dump(result,f,allow_nan=False,separators=(',',':'))
        f.write('\n')
    print(json.dumps(report))


if __name__=='__main__':
    main()
