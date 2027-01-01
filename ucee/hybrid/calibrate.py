"""Fit a bounded residual correction on the same logged practice rewards.

The trees estimate conditional errors of the linear comparison. Splits have
minimum support, shrinkage, and a finite depth. No identity features or stored
observations are needed at inference.
"""
from array import array
from bisect import bisect_left
from math import exp, fsum
from random import Random

from pattern_lab.offers import validate

SUPPORT = 36
BINS = 48


def discretize(values):
    distinct = sorted(set(values))
    cuts = distinct[:-1]
    if len(cuts)>BINS:
        cuts = [cuts[i*len(cuts)//BINS] for i in range(BINS)]
    return cuts, bytearray(bisect_left(cuts,x) for x in values)


def fit_tree(columns, grad, hess, logits, rng):
    def quality(g,h):
        return g*g/(h+2)

    def split(ids,depth):
        g,h = sum(map(grad.__getitem__,ids)), sum(map(hess.__getitem__,ids))
        best = quality(g,h)+.5
        partition = None
        if depth and len(ids)>=2*SUPPORT:
            for j in rng.sample(range(len(columns)),min(32,len(columns))):
                cuts, bins = columns[j]
                if not cuts:
                    continue
                counts = [0]*(len(cuts)+1)
                sums, weights = [0.]*len(counts), [0.]*len(counts)
                for i in ids:
                    b = bins[i]
                    counts[b] += 1
                    sums[b] += grad[i]
                    weights[b] += hess[i]
                n, left, mass = 0, 0., 0.
                for b,threshold in enumerate(cuts):
                    n += counts[b]
                    left += sums[b]
                    mass += weights[b]
                    if n<SUPPORT or len(ids)-n<SUPPORT:
                        continue
                    score = quality(left,mass)+quality(g-left,h-mass)
                    if score>best:
                        best = score
                        partition = j,threshold,b
        if partition is None:
            change = .35*max(-4.,min(4.,g/(h+2)))
            for i in ids:
                logits[i] += change
            return change
        j,threshold,b = partition
        bins = columns[j][1]
        lo,hi = [],[]
        for i in ids:
            (lo if bins[i]<=b else hi).append(i)
        return [j,threshold,split(lo,depth-1),split(hi,depth-1)]
    return split(range(len(logits)),5)


def calibrate(model,samples):
    columns = [array('d') for _ in model['weights']]
    logits,targets = [],[]
    rng = Random(73192)
    for features,reward in samples:
        logits.append(fsum(x*w for x,w in zip(features,model['weights'],strict=True)))
        targets.append(.5*(reward+1))
        for column,x in zip(columns,features,strict=True):
            column.append(x)
    model['trees'].extend(residual_trees(columns,logits,targets,rng))
    validate(model)


def residual_trees(columns,logits,targets,rng):
    """Boost from a supplied estimate. Updates the caller's logits in place."""
    bins = [discretize(c) for c in columns]
    trees = []
    for _ in range(16):
        preds = [1/(1+exp(-max(-40.,min(40.,v)))) for v in logits]
        grad = [y-p for y,p in zip(targets,preds)]
        hess = [p*(1-p) for p in preds]
        trees.append(fit_tree(bins,grad,hess,logits,rng))
    return trees
