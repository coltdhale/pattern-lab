"""Run the current room learner in a multi-stage switch-and-object challenge."""
import argparse
from copy import deepcopy
from pattern_lab.transition_policy import AdaptivePlanner, LearnedScope, TransitionPolicy
import json
import sqlite3
import time

from pattern_lab.challenge_world import ACTIONS, ChallengeWorld
from pattern_lab.policy import ActionValues
from pattern_lab.sensory_lab import SensoryLab


class Agent:
    def __init__(self, seed, representation='joint', *, cache_observations=True, remember_cues=False):
        self.db = sqlite3.connect(':memory:')
        self.sensory = SensoryLab(self.db)
        if representation == 'dynamic':
            self.policy = LearnedScope(ACTIONS, seed)
        elif representation == 'planner':
            self.policy = TransitionPolicy(ACTIONS, seed)
        else:
            self.policy = ActionValues(ACTIONS, seed, representation=representation, max_models=2048)
        self.cache = {}
        self.cache_observations = cache_observations
        self.remember_cues = remember_cues
        self.begin_episode()

    def begin_episode(self):
        self.recent_cue = ()

    def encode(self, observation, learn):
        key = (observation.image, observation.cue, learn)
        if not self.cache_observations or key not in self.cache:
            output = self.sensory.observe(image=observation.image, text=observation.cue,
                                          learn=learn, checkpoint=False, stream='challenge')
            if self.cache_observations:
                self.cache[key] = output
        else:
            output = self.cache[key]
        vision = [(tuple(o['region']), o['model_id']) for o in output['occurrences']
                  if o['channel'] == 'vision']
        cue = sorted({o['model_id'] for o in output['occurrences'] if o['channel'] == 'text'})
        if self.remember_cues:
            if cue:
                self.recent_cue = tuple(cue)
            elif self.recent_cue:
                cue = ['remembered:' + name for name in self.recent_cue]
        # A room adapter supplies known mark centers and observable stage indicators.
        marks = dict(vision)
        return (marks.get((1, 1), '?'), marks.get((5, 1), '?'), *cue,
                str(observation.position), str(observation.switch_on), str(observation.door_open),
                str(observation.carried), observation.feedback)

    def close(self):
        self.db.close()


def episode(world, agent, seed, learn, trace=False):
    agent.begin_episode()
    obs = world.reset(seed)
    planning = isinstance(agent.policy, (TransitionPolicy, AdaptivePlanner))
    if not planning:
        agent.policy.traces.clear()
    state = agent.encode(obs, learn)
    decision = agent.policy.choose(state, learn)
    steps = []
    total = 0.
    while True:
        previous = obs
        obs, reward, done = world.step(decision.action)
        total += reward
        next_state = None if done else agent.encode(obs, learn)
        if learn and planning:
            agent.policy.observe(state, decision.action, reward, next_state)
        next_decision = None if done else agent.policy.choose(next_state, learn)
        if learn and not planning:
            agent.policy.update(state, decision.action, reward, next_state,
                                next_decision.action if next_decision else None)
        if trace:
            steps.append(dict(observation=previous.__dict__, state=state, action=decision.action,
                              values=decision.values, reward=reward, result=obs.__dict__))
        if done:
            return dict(success=obs.feedback == 'goal complete', steps=world.steps,
                        reward=round(total, 3), reached_door=obs.door_open,
                        acquired=obs.carried, trace=steps)
        state, decision = next_state, next_decision


def run(seed, episodes):
    source = ChallengeWorld(seed)
    agent = Agent(seed)
    start = time.monotonic()
    checkpoints = []
    training_successes = 0
    for i in range(episodes):
        result = episode(source, agent, seed*100000+i, True)
        training_successes += result['success']
        if (i+1) % 100 == 0:
            checkpoints.append(dict(episodes=i+1, success=result['success'],
                                    contexts=len(agent.policy.weights)))
    source_checks = [episode(source, agent, 800000+seed*1000+j, False, trace=j == 0)
                     for j in range(40)]
    # Copy the actual learned state into fresh isolated agents.
    snapshot = agent.policy.snapshot()
    prior = Agent(seed+100)
    prior.sensory.lab = deepcopy(agent.sensory.lab)
    prior.cache = deepcopy(agent.cache)
    prior.policy = ActionValues.restore(snapshot)
    frozen = Agent(seed+200)
    frozen.sensory.lab = deepcopy(agent.sensory.lab)
    frozen.cache = deepcopy(agent.cache)
    frozen.policy = ActionValues.restore(snapshot)
    unrelated = Agent(seed+400)
    unrelated_world = ChallengeWorld(seed+1000)
    for i in range(episodes):
        episode(unrelated_world, unrelated, seed*100000+i, True)
    fresh = Agent(seed+300)
    # The novel room retains the word mapping but changes layout and controls.
    target = ChallengeWorld(seed, reverse=True, width=7, swap=True)
    arms = {'prior': prior, 'frozen': frozen, 'fresh': fresh, 'unrelated': unrelated}
    results = {}
    for name, learner in arms.items():
        probes = []
        for j in range(40):
            probes.append(episode(target, learner, 900000+seed*1000+j,
                                  learn=name != 'frozen', trace=j == 0))
        results[name] = dict(successes=sum(x['success'] for x in probes),
                             door=sum(x['reached_door'] for x in probes),
                             acquired=sum(x['acquired'] for x in probes),
                             mean_steps=sum(x['steps'] for x in probes)/len(probes),
                             first_trace=probes[0]['trace'])
    for item in (agent, prior, frozen, fresh, unrelated):
        item.close()
    return dict(seed=seed, source_training_episodes=episodes, source_successes=training_successes,
                source_evaluation=dict(successes=sum(x['success'] for x in source_checks),
                                       door=sum(x['reached_door'] for x in source_checks),
                                       acquired=sum(x['acquired'] for x in source_checks),
                                       first_trace=source_checks[0]['trace']),
                checkpoints=checkpoints,
                target=results, elapsed_seconds=round(time.monotonic()-start, 3))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--episodes', type=int, default=200)
    parser.add_argument('--seeds', type=int, default=3)
    args = parser.parse_args()
    if not 1 <= args.episodes <= 2000 or not 1 <= args.seeds <= 20:
        parser.error('episodes must be 1..2000 and seeds 1..20')
    print(json.dumps([run(seed, args.episodes) for seed in range(args.seeds)], indent=2))
