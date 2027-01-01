"""Estimate applicability of specialist practice using only anonymous evidence."""
import argparse
from array import array
import gzip
import json
from pathlib import Path
from random import Random

from pattern_lab.offers import context_features, validate
from .budget_practice import BATCHES
from .calibrate import residual_trees
from .practice import PRACTICE


def fit(folder,profile):
    validate(profile)
    columns = []
    outcomes = []
    rng = Random(751188)
    # Equal sampling gives the two practice sources equal prior probability.
    # No action result, evaluator, ID or audit seed participates in this fit.
    for target,prefix,seeds in ((0,'practice',PRACTICE),(1,'budget',BATCHES)):
        for seed in seeds:
            with gzip.open(folder/f'{prefix}-{seed}.json.gz','rt') as f:
                menus = [menu for menu,_,_ in json.load(f) if len(menu)>1]
            for menu in rng.sample(menus,700):
                context = context_features([x for _,x in rng.sample(menu,min(16,len(menu)))])
                if not columns:
                    columns = [array('d') for _ in context]
                for col,x in zip(columns,context,strict=True):
                    col.append(x)
                outcomes.append(target)
    support = residual_trees(columns,[0.]*len(outcomes),outcomes,rng)
    result = dict(profile,budget=dict(profile['budget'],support=support))
    validate(result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('profile',type=Path)
    parser.add_argument('output',type=Path)
    args = parser.parse_args()
    result = fit(args.folder,json.loads(args.profile.read_text()))
    with args.output.open('x') as out:
        json.dump(result,out,allow_nan=False,separators=(',',':'))
        out.write('\n')


if __name__=='__main__':
    main()
