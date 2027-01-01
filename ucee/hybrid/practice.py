"""Generate separate anonymous practice interactions for the offer learner.

Only work, attributes, the action taken and a subsequent binary result leave
the simulator. No feedback from primary, shifted check or qualification runs.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import gzip
import json
from pathlib import Path
from random import Random

from checks import catalog
from nextlab.grading import Problem, compile_panel


PRACTICE = tuple(range(620100,620108)) + tuple(range(1620100,1620104))


def experience(seed):
    if seed not in PRACTICE:
        raise ValueError('Not a practice seed')
    rng = Random(seed)
    rows = []
    for _,_,_,trials in compile_panel(catalog(),seed):
        for _,step in trials:
            if isinstance(step,Problem) or step.forced:
                continue
            while step is not None:
                menu = list(step.ledger)
                rng.shuffle(menu)
                # Mixed attempts provide feedback about less familiar options.
                # No outcome is queried before committing to an action.
                if rng.random()<.5:
                    choice = rng.randrange(len(menu))
                else:
                    attribute = rng.choice((0,5,5,5,8))
                    choice = min(range(len(menu)),key=lambda i:menu[i][3][attribute])
                name = menu[choice][2]
                evidence = [[work,[float(f'{v:.9g}') for v in vector]] for _,work,_,vector in menu]
                rows.append([evidence,choice,int(name in step.expected)])
                step = step.followup if name=='Inspect evidence' else None
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    args = parser.parse_args()
    with ProcessPoolExecutor(max_workers=3) as pool:
        for seed,rows in zip(PRACTICE,pool.map(experience,PRACTICE)):
            with gzip.open(args.output/f'practice-{seed}.json.gz','xt') as f:
                json.dump(rows,f,separators=(',',':'),allow_nan=False)
            print(seed,len(rows),flush=True)


if __name__=='__main__':
    main()
