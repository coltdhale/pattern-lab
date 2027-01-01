"""Fit a bounded offer model from independent practice interactions."""
import argparse
import gzip
import json
from pathlib import Path
from random import Random

from pattern_lab.offers import FIELDS, MODES, features, initial, learn
from .practice import PRACTICE
from .offer_overlap import frequency, signature


def samples(folder,mode,counts=None):
    rng = Random(204)
    for seed in PRACTICE:
        with gzip.open(folder/f'practice-{seed}.json.gz','rt') as f:
            rows = json.load(f)
        rng.shuffle(rows)
        for menu,choice,outcome in rows:
            if (not 0<=choice<len(menu) or outcome not in (0,1)
                    or any(len(v)!=len(FIELDS) or not all(0<=x<=1 for x in v) for _,v in menu)):
                raise ValueError('Malformed practice sample')
            if len(menu)==1:
                continue
            vector = menu[choice][1]
            # Match the largest menu a resident can observe in a single step.
            alternatives = [v for i,(_,v) in enumerate(menu) if i!=choice]
            if len(alternatives)>15:
                alternatives = rng.sample(alternatives,15)
            if counts is not None and counts[signature(menu)]!=1:
                continue
            yield features(mode,vector,alternatives),2*outcome-1


def fit(folder,mode,unique=False):
    counts = frequency(folder) if unique else None
    model = initial(mode)
    for inputs, reward in samples(folder,mode,counts):
        learn(model,inputs,reward)
    if mode=='calibrated':
        from .calibrate import calibrate
        calibrate(model,samples(folder,mode,counts))
    return model


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('mode',choices=MODES)
    parser.add_argument('output',type=Path)
    parser.add_argument('--unique', action='store_true',
                        help='Drop every menu that occurs twice or more in practice')
    args = parser.parse_args()
    model = fit(args.folder,args.mode,args.unique)
    with args.output.open('x') as out:
        json.dump(model,out,indent=2,allow_nan=False)
    print(model['mode'],model['observations'], 'training examples')


if __name__=='__main__':
    main()
