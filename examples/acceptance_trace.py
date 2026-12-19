"""Prequential XOR experiment with an independently randomized control."""
import math
import random
from collections import Counter, defaultdict

def run(seed, correlated=True, n=4000):
    rng=random.Random(seed); pairs=defaultdict(Counter); marginal=Counter(); loss_model=loss_base=0.0
    for i in range(n):
        x,y=rng.randrange(2),rng.randrange(2)
        counts=pairs[(x,y)]; p=(counts[1]+1)/(sum(counts.values())+2)
        baseline=(marginal[1]+1)/(sum(marginal.values())+2)
        z=x^y if correlated else rng.randrange(2)
        if i>=1000:
            loss_model-=math.log2(p if z else 1-p)
            loss_base-=math.log2(baseline if z else 1-baseline)
        counts[z]+=1; marginal[z]+=1
    return loss_model/(n-1000),loss_base/(n-1000)
if __name__=='__main__':
    for control in (False,True):
        scores=[run(seed,not control) for seed in range(5)]
        print(('independent control' if control else 'XOR'), 'model bits/event',round(sum(s[0] for s in scores)/5,4),'baseline bits/event',round(sum(s[1] for s in scores)/5,4), 'seeds',scores)
