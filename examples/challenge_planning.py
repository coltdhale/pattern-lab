"""Paired adaptation trials using the original sensory adapter and room."""
import json
from copy import deepcopy
from examples.integrated_challenge import Agent, episode
from pattern_lab.challenge_world import ChallengeWorld


def train(seed, vocabulary, mode):
    agent = Agent(seed, mode)
    world = ChallengeWorld(vocabulary)
    for i in range(1000):
        episode(world, agent, seed*100000+i, True)
    return agent


def evaluate(seed, source, config, learn=True, trace=False):
    agent = Agent(seed)
    agent.policy = deepcopy(source.policy)
    agent.sensory.lab = deepcopy(source.sensory.lab)
    agent.cache = deepcopy(source.cache)
    world = ChallengeWorld(seed, **config)
    trials = [episode(world, agent, 900000+seed*1000+i, learn, trace and i == 0)
              for i in range(40)]
    checks = [episode(world, agent, 950000+seed*1000+i, False) for i in range(40)]
    agent.close()
    return dict(successes=sum(t['success'] for t in trials),
                first_ten=sum(t['success'] for t in trials[:10]),
                doors=sum(t['reached_door'] for t in trials),
                frozen_after=sum(t['success'] for t in checks),
                actions=sum(t['steps'] for t in trials),
                corrections=getattr(agent.policy,'corrections',0)-getattr(source.policy,'corrections',0),
                remappings=getattr(agent.policy,'remappings',0)-getattr(source.policy,'remappings',0),
                trace=trials[0]['trace'])


def run(seed):
    prior = train(seed, seed, 'planner')
    local = Agent(seed)
    local.policy = deepcopy(prior.policy)
    local.policy.share = False
    local.sensory.lab = deepcopy(prior.sensory.lab)
    local.cache = deepcopy(prior.cache)
    fresh = Agent(seed,'planner')
    other = train(seed, seed+1000, 'planner')
    baseline = train(seed,seed,'joint')
    combined = dict(width=7, reverse=True, swap=True)
    cases = {'source': (prior, {}, False), 'reverse': (prior, dict(reverse=True), True),
             'swap': (prior, dict(swap=True), True), 'wide': (prior, dict(width=7), True),
             'combined': (prior, combined, True), 'local': (local, combined, True), 'frozen': (prior, combined, False),
             'fresh': (fresh, combined, True), 'other_vocab': (other, combined, True),
             'joint': (baseline, combined, True)}
    results = {name:evaluate(seed, *args, trace=seed==0 and name in ('combined','joint'))
               for name,args in cases.items()}
    for agent in (prior, local, fresh, other, baseline):
        agent.close()
    return dict(seed=seed, results=results)


if __name__ == '__main__':
    print(json.dumps([run(seed) for seed in range(20)],indent=2))
