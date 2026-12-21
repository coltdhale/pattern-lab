"""Evaluate the source checkpoint under one environmental change at a time."""
import json
from copy import deepcopy
from examples.integrated_challenge import Agent, episode
from pattern_lab.challenge_world import ChallengeWorld
from pattern_lab.policy import ActionValues


def run(seed, representation):
    source = ChallengeWorld(seed)
    agent = Agent(seed, representation)
    for i in range(1000):
        episode(source, agent, seed * 100000 + i, True)
    snapshot = agent.policy.snapshot()
    scenarios = {'unchanged': {}, 'reverse': {'reverse': True},
                 'wider': {'width': 7}, 'swap': {'swap': True},
                 'combined': {'reverse': True, 'width': 7, 'swap': True}}
    report = {}
    for label, config in scenarios.items():
        world = ChallengeWorld(seed, **config)
        learner = Agent(seed)
        learner.policy = ActionValues.restore(snapshot)
        learner.sensory.lab = deepcopy(agent.sensory.lab)
        learner.cache = deepcopy(agent.cache)
        trials = [episode(world, learner, 900000 + seed*1000+j, True, trace=j == 0)
                  for j in range(40)]
        report[label] = dict(success=sum(x['success'] for x in trials),
                             door=sum(x['reached_door'] for x in trials),
                             object=sum(x['acquired'] for x in trials),
                             trace=trials[0]['trace'])
        learner.close()
    agent.close()
    return dict(seed=seed, representation=representation, scenarios=report)


if __name__ == '__main__':
    print(json.dumps([run(seed, mode) for mode in ('joint', 'independent', 'factorized') for seed in range(5)], indent=2))
