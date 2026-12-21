"""Test repeated control changes on one uninterrupted policy per new seed."""
import json

from examples.challenge_planning import train
from examples.integrated_challenge import episode
from pattern_lab.challenge_world import ChallengeWorld


def run(seed):
    agent = train(seed, seed, 'planner')
    phases = []
    for index, reverse in enumerate((True, False, True, False)):
        world = ChallengeWorld(seed, width=7, reverse=reverse, swap=True)
        before = agent.policy.remappings
        trials = [episode(world, agent, 20000000 + seed * 1000 + index * 40 + i, True)
                  for i in range(40)]
        phases.append(dict(reverse=reverse, successes=sum(t['success'] for t in trials),
                           first_ten=sum(t['success'] for t in trials[:10]),
                           remappings=agent.policy.remappings - before))
    agent.close()
    return dict(seed=seed, phases=phases)


if __name__ == '__main__':
    print(json.dumps([run(seed) for seed in range(20, 30)], indent=2))
