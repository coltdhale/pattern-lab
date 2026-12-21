"""Can a correction depend jointly on text and vision?"""
from copy import deepcopy
import json

from examples.challenge_planning import train
from examples.challenge_scope import ConditionalRoom
from examples.integrated_challenge import Agent, episode
from pattern_lab.challenge_world import ChallengeWorld
from pattern_lab.transition_policy import AdaptivePlanner, LearnedScope


class JointRoom(ChallengeWorld):
    def reset(self, seed):
        obs = super().reset(seed)
        self.reverse = (obs.cue == self.words[0]) != bool(self.left_mark)
        return obs


def run(seed):
    source = train(seed, seed, 'planner')
    results = {}
    for case, worlds in {
        'joint': [JointRoom(seed)],
        'combined': [ChallengeWorld(seed, width=7, reverse=True, swap=True)],
        'changing': [ConditionalRoom(seed), ChallengeWorld(seed, reverse=True), JointRoom(seed)]
    }.items():
        results[case] = {}
        for mode, factory in [('adaptive', AdaptivePlanner), ('fields', LearnedScope.from_source)]:
            agent = Agent(seed)
            agent.policy = factory(source.policy)
            if mode != 'adaptive':
                agent.policy.extend = mode == 'greedy'
                agent.policy.history_limit = 32
            agent.sensory.lab = deepcopy(source.sensory.lab)
            agent.cache = deepcopy(source.cache)
            blocks = []
            for index, world in enumerate(worlds):
                scores = [episode(world, agent, 5000000 + seed*1000 + index*100 + i,
                                  i < 40)['success'] for i in range(80)]
                blocks.append(dict(learning=sum(scores[:40]), frozen=sum(scores[40:]),
                                   fields=list(getattr(agent.policy, 'fields', {}).values())))
            results[case][mode] = blocks
            agent.close()
    source.close()
    return dict(seed=seed, results=results)


if __name__ == '__main__':
    print(json.dumps([run(seed) for seed in range(60, 80)], indent=2))
