"""Cold-start, continuously scored instruction, information and arithmetic tasks."""
import argparse
from collections import Counter
from dataclasses import dataclass
import json
import random

from examples.integrated_challenge import Agent
from pattern_lab.challenge_world import ACTIONS, Observation
from pattern_lab.continual_relations import ProvisionalRelations
from pattern_lab.relations import Value
from pattern_lab.world import MARKS


@dataclass(frozen=True)
class Task:
    name: str
    examples: tuple = (0, 1, 2, 3)
    covered: bool = False
    fleeting: bool = False
    reversed: bool = False
    arithmetic: str = 'multiply'


TASKS = (
    Task('three combinations', (0, 1, 2)),
    Task('fourth combination added'),
    Task('covered objects', covered=True, arithmetic='subtract'),
    Task('cue disappears on inspection', covered=True, fleeting=True, arithmetic='subtract'),
    Task('reversed controls', reversed=True, arithmetic='divide'),
    Task('original conditions return'),
)


def number(x):
    return Value('scalar', '', '', x)


class Workshop:
    def __init__(self, rng, words, task, combo):
        self.task = task
        verb, noun = divmod(combo, 2)
        self.cue = words[verb] + ' ' + words[2 + noun]
        self.target = verb ^ noun
        self.left = rng.randrange(2)
        self.inspected = False
        self.steps = 0
        self.truncated = False

    def scene(self):
        cue = '' if self.task.fleeting and self.inspected else self.cue
        if self.task.covered and not self.inspected:
            image = '.......\n.......\n.......'
        else:
            image = '\n'.join(a + '.' + b for a, b in zip(MARKS[self.left], MARKS[1-self.left]))
        return Observation(image, cue, 0, False, False, False, '')

    def step(self, action):
        self.steps += 1
        if action in ('left', 'right'):
            correct = ((action == 'right') ^ self.task.reversed) == (self.target != self.left)
            return True, 1 if correct else -1
        if action == 'interact':
            self.inspected = True
        self.truncated = self.steps >= 4
        return (True, -1) if self.truncated else (False, -.02)


def run(seed, episodes=64):
    rng = random.Random(seed)
    words = rng.sample(('dak', 'tir', 'lom', 'vek', 'paz', 'nus', 'bif', 'gex'), 4)
    agent = Agent(seed, 'planner', cache_observations=False, remember_cues=True)
    arithmetic = ProvisionalRelations(('x', 'y'))
    baseline_rng = random.Random(seed + 1000000)
    meter_rng = random.Random(seed + 2000000)
    groups = []
    trace = []
    try:
        for task in TASKS:
            combos = [task.examples[i % len(task.examples)] for i in range(episodes)]
            rng.shuffle(combos)
            totals = Counter()
            for index, combo in enumerate(combos):
                world = Workshop(rng, words, task, combo)
                control = Workshop(baseline_rng, words, task, combo)
                control.left = world.left
                while True:
                    done, reward = control.step(baseline_rng.choice(ACTIONS))
                    if done:
                        totals['random_success'] += reward > 0
                        break
                agent.begin_episode()
                state = agent.encode(world.scene(), True)
                while True:
                    x, y = meter_rng.randint(-30, 30), meter_rng.choice(range(1, 31))
                    inputs = {'x': number(x), 'y': number(y)}
                    decision = agent.policy.choose(state, learn=True)
                    estimate = arithmetic.issue(inputs)
                    # Both outputs are fixed before either consequence is observed.
                    done, reward = world.step(decision.action)
                    target = {'multiply': x*y, 'subtract': x-y, 'divide': x/y}[task.arithmetic]
                    totals['actions'] += 1
                    totals['meter_answers'] += estimate.reason is None
                    totals['meter_correct'] += estimate.data == target
                    arithmetic.resolve(number(target))
                    successor = None if done else agent.encode(world.scene(), True)
                    if done:
                        agent.policy.observe_terminal(state, decision.action, reward, truncated=world.truncated)
                    else:
                        agent.policy.observe(state, decision.action, reward, successor)
                    if seed == 500 and index == 0:
                        trace.append(dict(task=task.name, state=state, action=decision.action,
                                          estimate=estimate.data, meter_target=target, reward=reward))
                    if done:
                        won = reward > 0
                        totals['episodes'] += 1
                        totals['success'] += won
                        totals['inspected'] += world.inspected
                        totals['early_success'] += won and index < 16
                        totals['late_success'] += won and index >= episodes-16
                        if combo == 3:
                            totals['combo4_attempts'] += 1
                            totals['combo4_success'] += won
                            if totals['combo4_attempts'] == 1:
                                totals['combo4_first'] = int(won)
                        break
                    state = successor
            groups.append(dict(task=task.name, counts=dict(totals), edges=len(agent.policy.edges),
                               calculators=len(arithmetic.graph.definitions),
                               planner=agent.policy.status(), arithmetic=arithmetic.graph.status()))
        return dict(seed=seed, groups=groups, trace=trace, sensory=agent.sensory.status())
    finally:
        agent.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--first', type=int, default=500)
    parser.add_argument('--seeds', type=int, default=12)
    parser.add_argument('--episodes-per-task', type=int, default=64)
    args = parser.parse_args()
    if args.episodes_per_task < 32 or args.seeds < 1:
        parser.error('use at least 32 episodes per task and one seed')
    for seed in range(args.first, args.first + args.seeds):
        print(json.dumps(run(seed, args.episodes_per_task)), flush=True)
