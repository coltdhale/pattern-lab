"""Fit an optional correction to a frozen calibrated model on practice only."""
import argparse
from array import array
import gzip
import json
from math import exp
from pathlib import Path
from random import Random

from pattern_lab.offers import budget_inputs, features, log_odds, validate
from .budget_practice import BATCHES
from .calibrate import residual_trees
from .practice import PRACTICE


def interactions(folder, extra):
    rng = Random(8251)
    sources = [('practice',PRACTICE)]
    if extra:
        sources.append(('budget',BATCHES))
    for prefix,seeds in sources:
        for seed in seeds:
            with gzip.open(folder/f'{prefix}-{seed}.json.gz','rt') as f:
                for menu,choice,success in json.load(f):
                    if len(menu)<2:
                        continue
                    option = menu.pop(choice)
                    if len(menu)>15:
                        menu = rng.sample(menu,15)
                    yield option,menu,success


def reliability(logits, targets):
    """Fit inverse temperature by minimizing Bernoulli loss on practice.

    The derivative is monotone. Keep the sign and only soften overconfidence.
    """
    lo,hi = 0.,1.
    for _ in range(18):
        beta = .5*(lo+hi)
        slope = sum(z*(1/(1+exp(-max(-40.,min(40.,beta*z))))-y)
                    for z,y in zip(logits,targets,strict=True))
        if slope>0:
            hi = beta
        else:
            lo = beta
    return hi


def rescale(profile,beta):
    """Absorb temperature into coefficients so subsequent updates use normal logits."""
    def shrink(tree):
        if isinstance(tree,list):
            return [tree[0],tree[1],shrink(tree[2]),shrink(tree[3])]
        return tree*beta
    return dict(profile,weights=[w*beta for w in profile['weights']],
                trees=[shrink(tree) for tree in profile['trees']])


def fit(profile,rows,tempered=False):
    validate(profile)
    if profile['mode']!='calibrated' or 'budget' in profile:
        raise ValueError('Use the initial calibrated model as the anchor')
    columns,logits,targets = [],[],[]
    for option,others,label in rows:
        x = features('calibrated',option[1],[v for _,v in others])
        logits.append(log_odds(profile,x))
        targets.append(label)
        values = budget_inputs(option,others)
        if not columns:
            columns = [array('d') for _ in values]
        for column,value in zip(columns,values,strict=True):
            column.append(value)
    if tempered:
        beta = reliability(logits,targets)
        profile = rescale(profile,beta)
        logits = [z*beta for z in logits]
    trees = residual_trees(columns,logits,targets,Random(1527))
    result = dict(profile,budget=dict(version=1,trees=trees,examples=len(targets)))
    validate(result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('anchor',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--extra',action='store_true')
    parser.add_argument('--tempered',action='store_true')
    args = parser.parse_args()
    result = fit(json.loads(args.anchor.read_text()),interactions(args.folder,args.extra),args.tempered)
    with args.output.open('x') as f:
        json.dump(result,f,allow_nan=False,separators=(',',':'))
        f.write('\n')
    print(result['budget']['examples'],'examples')


if __name__=='__main__':
    main()
