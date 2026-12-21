"""Compare fixed and adaptive sharing under stationary and shifting controls."""
import json
from collections import Counter
from copy import deepcopy

from examples.challenge_scope import ConditionalRoom
from examples.challenge_planning import train
from examples.integrated_challenge import Agent, episode
from pattern_lab.challenge_world import ChallengeWorld
from pattern_lab.transition_policy import AdaptivePlanner


def run(seed):
    source = train(seed, seed, 'planner')
    results = {}
    for case, worlds in {
        'combined': [ChallengeWorld(seed, width=7, reverse=True, swap=True)],
        'changing': [ConditionalRoom(seed), ChallengeWorld(seed, reverse=True),
                     ConditionalRoom(seed)],
    }.items():
        results[case] = {}
        for mode in ('global', 'scoped', 'local', 'adaptive'):
            agent = Agent(seed)
            agent.policy = deepcopy(source.policy)
            if mode == 'adaptive':
                agent.policy = AdaptivePlanner(source.policy)
            else:
                agent.policy.share = mode != 'local'
                agent.policy.scoped = mode == 'scoped'
            agent.sensory.lab = deepcopy(source.sensory.lab)
            agent.cache = deepcopy(source.cache)
            blocks = []
            for index, world in enumerate(worlds):
                counts = Counter()
                choices = Counter()
                for i in range(80):
                    learn = i < 40
                    if learn:
                        choices[getattr(agent.policy, 'selected', mode)] += 1
                    trial = episode(world, agent, 4000000 + seed * 1000 + index * 100 + i, learn)
                    counts['learning' if learn else 'frozen'] += trial['success']
                blocks.append(dict(counts, starts=choices, final=getattr(agent.policy, 'selected', mode),
                                   cumulative_switches=getattr(agent.policy, 'switches', 0)))
            results[case][mode] = blocks
            agent.close()
    source.close()
    return dict(seed=seed, results=results)


if __name__ == '__main__':
    print(json.dumps([run(seed) for seed in range(40, 60)], indent=2))
