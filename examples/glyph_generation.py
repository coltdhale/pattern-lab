"""Compositional glyph generation pilot. The scorer alone can inspect the target rule."""
from collections import Counter
import argparse
import json
import random
from .reward_transfer import World, IDENTITIES
from pattern_lab.reward_transfer import CueChoice, PairRewards
from pattern_lab.hierarchy import Hierarchy
from pattern_lab.grounded_outcome import row_signals
from pattern_lab.row_generator import RowGenerator


def trial(seed, sweep=False, diversify=False):
    world = World(seed)
    rng = random.Random(seed+812)
    graph = Hierarchy(minimum=12,seed=seed)
    table = PairRewards()
    generator = RowGenerator()
    seen = set()
    for _ in range(64):
        block = list(IDENTITIES)
        rng.shuffle(block)
        for identity in block:
            # Only half the combinations of ornament and background occur.
            image = world.image(identity, identity[2])
            seen.add(image)
            generator.observe(image)
            signals = row_signals(world.bank, image)
            graph.learn(signals, world.category(identity))
            table.learn(signals, world.category(identity))

    true = CueChoice(world.bank,graph)
    simple = CueChoice(world.bank,table)
    masked = CueChoice(world.bank,graph,mask=True)
    memory = []
    probes = world.probes(False)
    for _ in range(8):
        a,b,cue,target = rng.choice(probes)
        action = rng.randrange(2)
        identity = (a,b)[action]
        image = world.image(identity,identity[2])
        reward = int(action==target)
        for learner in (true,masked,simple):
            learner.reinforce(cue,learner.encode(image),reward)
        if reward:
            memory.append((cue,image))

    # Enumerate legal renders only inside the evaluator.
    answers = {world.image(i,bg): world.cues[world.category(i)] for i in IDENTITIES for bg in (0,1)}
    scores = {}
    example = None
    if diversify:
        results = {}
        for mode in ('best', 'first_positive'):
            draw = random.Random(seed+934)
            correct = novel = novel_correct = 0
            distinct = set()
            for j in range(128):
                cue = world.cues[j%2]
                image = generator.generate(cue, true, draw, budget=32,
                                           accept_positive=mode == 'first_positive')
                fits = answers.get(image) == cue
                correct += fits
                novel += image not in seen
                if fits and image not in seen:
                    novel_correct += 1
                    distinct.add(image)
            results[mode] = dict(requests=128, correct=correct, novel=novel,
                                 novel_correct=novel_correct, distinct_novel_correct=len(distinct))
        return dict(seed=seed, scores=results)
    if sweep:
        budgets = (1, 2, 4, 8, 16, 32, 64)
        scores = {k: Counter() for k in budgets}
        distinct = {k: set() for k in budgets}
        draw = random.Random(seed+934)
        for j in range(128):
            cue = world.cues[j%2]
            samples = [generator.draw(draw) for _ in range(max(budgets))]
            best_score = float('-inf')
            for n, candidate in enumerate(samples, start=1):
                value = true.value(cue,true.encode(candidate))
                if value > best_score:
                    best, best_score = candidate, value
                if n in scores:
                    correct = answers.get(best)==cue
                    novel = best not in seen
                    scores[n].update(dict(requests=1, correct=correct, novel=novel,
                                          novel_correct=novel and correct))
                    if novel and correct:
                        distinct[n].add(best)
        return dict(seed=seed,scores={k:dict(v,distinct_novel_correct=len(distinct[k]))
                                      for k,v in scores.items()})
    for arm in ('guided','table','masked','unguided','retrieve'):
        draw = random.Random(seed+934)
        counts = Counter()
        distinct = set()
        successful_novel = set()
        for j in range(128):
            cue = world.cues[j%2]
            if arm == 'retrieve':
                eligible = [img for name,img in memory if name==cue]
                image = draw.choice(eligible) if eligible else None
            else:
                policy = {'guided': true, 'masked': masked, 'table': simple, 'unguided': true}[arm]
                image = generator.generate(cue,policy,draw,budget=1 if arm=='unguided' else 8)
            novel = image is not None and image not in seen
            correct = answers.get(image)==cue
            counts.update(dict(requests=1,correct=correct,novel=novel,novel_correct=novel and correct))
            if correct and novel:
                successful_novel.add(image)
            if image:
                distinct.add(image)
            if seed==401 and arm=='guided' and novel and correct and example is None:
                example = dict(cue=cue,pixels=image)
        scores[arm] = dict(counts,distinct=len(distinct), distinct_novel_correct=len(successful_novel))
    return dict(seed=seed,scores=scores,example=example)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--sweep', action='store_true')
    group.add_argument('--diversify', action='store_true')
    args = parser.parse_args()
    seeds = range(421,441) if args.sweep else range(401,421)
    if args.diversify:
        seeds = range(441,461)
    print(json.dumps([trial(seed,args.sweep,args.diversify) for seed in seeds],indent=1))
