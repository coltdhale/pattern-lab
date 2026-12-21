"""Paired trials with controls depending on the visible cue or changing globally."""
import json
from copy import deepcopy

from examples.challenge_planning import train
from examples.integrated_challenge import Agent, episode
from pattern_lab.challenge_world import ChallengeWorld


class ConditionalRoom(ChallengeWorld):
    def reset(self, seed):
        obs = super().reset(seed)
        self.reverse = obs.cue == self.words[0]
        return obs


def run(seed):
    source = train(seed, seed, 'planner')
    results = {}
    for case, world in [('conditional', ConditionalRoom(seed)),
                        ('combined', ChallengeWorld(seed, width=7, reverse=True, swap=True))]:
        for mode in ('global', 'scoped', 'local'):
            agent = Agent(seed)
            agent.policy = deepcopy(source.policy)
            agent.policy.share = mode != 'local'
            agent.policy.scoped = mode == 'scoped'
            agent.sensory.lab = deepcopy(source.sensory.lab)
            agent.cache = deepcopy(source.cache)
            counts = {}
            for phase, learn in [('adaptive', True), ('frozen', False)]:
                for i in range(40):
                    trial = episode(world, agent, 3000000 + seed * 100 + i + (0 if learn else 40), learn)
                    group = phase + ('_reversed' if world.reverse else '_unchanged')
                    row = counts.setdefault(group, [0, 0])
                    row[0] += trial['success']
                    row[1] += 1
            results[case + '_' + mode] = counts
            agent.close()
    source.close()
    return dict(seed=seed, results=results)


if __name__ == '__main__':
    print(json.dumps([run(seed) for seed in range(30, 40)], indent=2))
