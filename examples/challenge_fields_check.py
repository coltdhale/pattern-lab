"""Use an independent, visible signal in place of target position."""
import json
import random
from copy import deepcopy

from examples.challenge_fields import ChallengeWorld, Agent, episode, AdaptivePlanner, LearnedScope


class SignalRoom(ChallengeWorld):
    def __init__(self, seed, triple=False):
        super().__init__(seed)
        self.enabled = False
        self.triple = triple

    def reset(self, seed):
        obs = super().reset(seed)
        self.signal = random.Random(seed + 10000000).randrange(2)
        self.reverse = self.enabled and ((obs.cue == self.words[0]) != bool(self.signal))
        if self.enabled and self.triple:
            self.reverse ^= bool(self.left_mark)
        return obs


class SignalAgent(Agent):
    def __init__(self, seed, world):
        super().__init__(seed, 'planner')
        self.world = world

    def encode(self, observation, learn):
        return super().encode(observation, learn) + (self.world.signal,)


def run(seed, triple=False, dynamic=False):
    world = SignalRoom(seed, triple)
    source = SignalAgent(seed, world)
    for i in range(1000):
        episode(world, source, seed * 100000 + i, True)
    world.enabled = True
    result = {}
    modes = [('adaptive', AdaptivePlanner), ('fields', LearnedScope.from_source)]
    if triple:
        modes.append(('greedy', LearnedScope.from_source))
    if dynamic:
        modes = [('dynamic', LearnedScope.from_source)]
    for mode, factory in modes:
        agent = SignalAgent(seed, world)
        agent.policy = factory(source.policy)
        if mode in ('fields', 'greedy'):
            agent.policy.extend = mode == 'greedy'
            agent.policy.history_limit = 32
        agent.sensory.lab = deepcopy(source.sensory.lab)
        agent.cache = deepcopy(source.cache)
        trials = [episode(world, agent, 12000000 + seed*100 + i, i < 40)['success']
                  for i in range(80)]
        result[mode] = dict(learning=sum(trials[:40]), frozen=sum(trials[40:]),
                            fields=list(getattr(agent.policy, 'fields', {}).values()))
        agent.close()
    source.close()
    return dict(seed=seed, results=result)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--triple', action='store_true')
    triple = parser.parse_args().triple
    seeds = range(90, 100) if triple else range(80, 90)
    print(json.dumps([run(seed, triple) for seed in seeds], indent=2))
