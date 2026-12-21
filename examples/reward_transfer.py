"""Reward transfer trial. Run as python -m examples.reward_transfer."""
from collections import Counter
from itertools import product
import argparse
import json
import random
from pattern_lab.grounding import Grounding
from pattern_lab.grounded_outcome import row_signals
from pattern_lab.hierarchy import Hierarchy
from pattern_lab.reward_transfer import AdaptiveCueChoice, CueChoice, PairRewards

CHECKS = (0, 1, 2, 4, 8, 16, 32, 64, 128)
IDENTITIES = tuple(product(range(2), repeat=3))


class World:
    def __init__(self, seed):
        rng = random.Random(seed)
        self.rows = ['#' + format(i,'04b').translate(str.maketrans('01','.#')) + '#' for i in range(12)]
        rng.shuffle(self.rows)
        self.flip = rng.randrange(2)
        self.cues = ['mip', 'zav']
        rng.shuffle(self.cues)
        self.bank = Grounding()
        for i, row in enumerate(self.rows):
            self.bank.teach('\n'.join([row]*3), str(i))

    def image(self, identity, background):
        x,y,z = identity
        return '\n'.join(self.rows[i] for i in (x, 4+z, 6+background, 2+y))

    def category(self, identity, shift=False):
        x,y,z = identity
        return x ^ (z if shift else y) ^ self.flip

    def probes(self, shift):
        return [(a,b,self.cues[category],int(self.category(b,shift)==category))
                for a,b in product(IDENTITIES,repeat=2) if self.category(a,shift)!=self.category(b,shift)
                for category in (0,1)]


def pretrain(world, seed):
    rng = random.Random(seed+1000)
    other_rng = random.Random(seed+2000)
    graph = Hierarchy(minimum=12, seed=seed)
    shuffled = Hierarchy(minimum=12, seed=seed)
    table = PairRewards()
    for _ in range(32):
        block = list(product(IDENTITIES, range(2)))
        rng.shuffle(block)
        noise = [0,1]*8
        other_rng.shuffle(noise)
        for (identity,bg), arbitrary in zip(block,noise):
            signals = row_signals(world.bank, world.image(identity,bg))
            reward = world.category(identity)
            graph.learn(signals,reward)
            shuffled.learn(signals,arbitrary)
            table.learn(signals,reward)
    return graph, shuffled, table


def run(seed, shift, adaptive=False):
    world = World(seed)
    graph, shuffled, table = pretrain(world,seed)
    probes = world.probes(shift)
    rng = random.Random(seed+3000)
    schedule = [(rng.choice(probes), rng.randrange(2),rng.randrange(2,4),rng.randrange(2,4))
                for _ in range(CHECKS[-1])]
    result = {}
    trace = None
    arms = [('related',graph),('masked',graph),('fresh',None),
            ('unrelated',shuffled),('table',table)]
    if adaptive:
        arms = [('related',graph), ('fresh', None), ('adaptive',graph)]
    for arm,source in arms:
        learner = (AdaptiveCueChoice(world.bank, source) if arm == 'adaptive'
                   else CueChoice(world.bank,source,mask=arm=='masked'))
        cache = {(identity,bg):learner.encode(world.image(identity,bg))
                 for identity,bg in product(IDENTITIES,range(2,5))}
        curve, lesion_curve = [], []
        for n in range(129):
            if n in CHECKS:
                totals = Counter()
                for a,b,cue,target in probes:
                    objects = (cache[a,4],cache[b,4])
                    for lesion in (False,True):
                        totals[lesion] += learner.choose(cue,objects,lesion=lesion)==target
                curve.append(totals[False])
                lesion_curve.append(totals[True])
                if arm=='related' and n==8 and seed==301:
                    trace = dict(cue=cue,images=[world.image(i,4) for i in (a,b)],
                                 source_models=[o[2] for o in objects],
                                 source_values=[o[1] for o in objects],
                                 choice_values=[learner.value(cue,o) for o in objects],
                                 chosen=learner.choose(cue,objects),target=target)
            if n < 128:
                (a,b,cue,target),action,bg1,bg2 = schedule[n]
                chosen = (cache[a,bg1],cache[b,bg2])[action]
                learner.reinforce(cue,chosen,int(action==target))
        hit = next((k for k,p,q in zip(CHECKS,curve,curve[1:])
                    if min(p,q)>=.8*len(probes)),None)
        result[arm] = dict(correct=curve, masked_at_probe=lesion_curve,criterion=hit)
    return dict(seed=seed,shift=shift, probes=len(probes),source_definitions=len(graph.definitions),
                arms=result,trace=trace)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--adaptive', action='store_true')
    args = parser.parse_args()
    seeds = range(321,341) if args.adaptive else range(301,321)
    print(json.dumps(dict(checkpoints=CHECKS, runs=[run(s,shift,args.adaptive) for s in seeds
                                                    for shift in (False,True)]),indent=1))
