"""Reproducible reward-only room experiments with independent controls."""
import argparse
from collections import deque
import json
import random
import sqlite3
from statistics import mean

from pattern_lab.policy import RoomAgent, run_episode
from pattern_lab.world import RoomCondition, RoomWorld


def schedule(seed, count, *, movement=False, delayed=False):
    if count <= 0 or count % 4:
        raise ValueError('episode count must be a positive multiple of four')
    rng = random.Random(seed)
    conditions = [
        RoomCondition(target, side, rng.randrange(1, 4) if movement else 2,
                      delayed and repetition % 4 == 0)
        for repetition in range(count // 4)
        for target in range(2) for side in range(2)
    ]
    rng.shuffle(conditions)
    return conditions


def evaluate(world, agent, conditions, *, mask_cue=False):
    rows = [run_episode(world, agent, condition, learn=False, mask_cue=mask_cue)
            for condition in conditions]
    delayed = [row for condition, row in zip(conditions, rows) if condition.delayed]
    immediate = [row for condition, row in zip(conditions, rows) if not condition.delayed]
    result = {'success': sum(row['success'] for row in rows), 'episodes': len(rows),
              'mean_steps': round(mean(row['steps'] for row in rows), 3),
              'mean_reward': round(mean(row['reward'] for row in rows), 3)}
    if delayed:
        result.update(delayed_success=sum(row['success'] for row in delayed),
                      delayed_episodes=len(delayed),
                      delayed_waits=sum(row['actions'].get('wait', 0) > 0 for row in delayed),
                      immediate_waits=sum(row['actions'].get('wait', 0) > 0 for row in immediate))
    return result


def random_control(world, conditions, seed):
    rng = random.Random(seed)
    successes = 0
    steps = []
    for condition in conditions:
        world.reset(condition=condition)
        while True:
            result = world.step(rng.choice(world.actions))
            if result.done:
                successes += result.success
                steps.append(world.steps)
                break
    return {'success': successes, 'episodes': len(conditions), 'mean_steps': round(mean(steps), 3)}


def train(world, agent, conditions):
    return [run_episode(world, agent, condition)['success'] for condition in conditions]


def choice_experiment(seed):
    world = RoomWorld(seed)
    training = schedule(seed + 1000, 400, delayed=True)
    evaluation = schedule(seed + 2000, 100, delayed=True)
    results = {}
    with sqlite3.connect(':memory:') as db:
        agent = RoomAgent(db, world.actions, seed)
        train(world, agent, training[:200])
        agent.checkpoint()
        agent = RoomAgent.load(db)
        train(world, agent, training[200:])
        agent.checkpoint()
        results['learned'] = evaluate(world, agent, evaluation)
        results['masked_cue'] = evaluate(world, agent, evaluation, mask_cue=True)
        results['learned_contexts'] = len(agent.policy.weights)
        results['sensory_models'] = agent.sensory.status()

        reversed_world = RoomWorld(seed, reverse_controls=True)
        results['reversed_before'] = evaluate(reversed_world, agent, evaluation)
        successes = deque(maxlen=50)
        recovered = None
        for episode, condition in enumerate(schedule(seed + 3000, 240, delayed=True), 1):
            successes.append(run_episode(reversed_world, agent, condition)['success'])
            if len(successes) == 50 and sum(successes) >= 40 and recovered is None:
                recovered = episode
        results['recovery_episodes'] = recovered
        results['reversed_after'] = evaluate(reversed_world, agent, evaluation)

    for representation in ('independent', 'frequency'):
        with sqlite3.connect(':memory:') as db:
            control = RoomAgent(db, world.actions, seed, representation)
            train(world, control, training)
            results[representation] = evaluate(world, control, evaluation)
    results['random'] = random_control(world, evaluation, seed + 4000)
    return results


def reward_graph_experiment(seed):
    world = RoomWorld(seed)
    training = schedule(seed + 8000, 400)
    evaluation = schedule(seed + 9000, 100)
    with sqlite3.connect(':memory:') as db:
        agent = RoomAgent(db, world.actions, seed, representation='hierarchy')
        train(world, agent, training[:200])
        agent.checkpoint()
        agent = RoomAgent.load(db)
        train(world, agent, training[200:])
        agent.checkpoint()
        result = evaluate(world, agent, evaluation)
        definitions = {action: len(graph.definitions)
                       for action, graph in agent.policy.models.items()}
        agent.policy.disabled = True
        ablated = evaluate(world, agent, evaluation)
        return {'learned': result, 'ablated': ablated, 'action_models': definitions}


def representation_probe(world, agent):
    states = []
    for target in range(2):
        for side in range(2):
            agent.begin()
            states.append(agent.observe(world.reset(condition=RoomCondition(target, side)), learn=False))
    return states


def movement_experiment(seed):
    world = RoomWorld(seed, mode='movement')
    training = schedule(seed + 5000, 600, movement=True)
    evaluation = schedule(seed + 6000, 100, movement=True)
    with sqlite3.connect(':memory:') as db:
        agent = RoomAgent(db, world.actions, seed)
        train(world, agent, training)
        agent.checkpoint()
        agent = RoomAgent.load(db)
        learned = evaluate(world, agent, evaluation)
        masked = evaluate(world, agent, evaluation, mask_cue=True)
        probe_before = representation_probe(world, agent)
        results = {'learned': learned, 'masked_cue': masked,
                   'random': random_control(world, evaluation, seed + 7000),
                   'learned_contexts': len(agent.policy.weights),
                   'sensory_models': agent.sensory.status()}
        reversed_world = RoomWorld(seed, mode='movement', reverse_controls=True)
        results['reversed_before'] = evaluate(reversed_world, agent, evaluation)
        successes = deque(maxlen=50)
        recovered = None
        for episode, condition in enumerate(schedule(seed + 10000, 600, movement=True), 1):
            successes.append(run_episode(reversed_world, agent, condition)['success'])
            if len(successes) == 50 and sum(successes) >= 40 and recovered is None:
                recovered = episode
        results['recovery_episodes'] = recovered
        results['reversed_after'] = evaluate(reversed_world, agent, evaluation)
        results['representation_ids_retained'] = probe_before == representation_probe(world, agent)
        return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seeds', type=int, default=5, choices=range(1, 6))
    parser.add_argument('--mode', choices=('choice', 'movement', 'graph', 'both'), default='both')
    args = parser.parse_args()
    for seed in range(args.seeds):
        results = {'seed': seed}
        if args.mode in ('choice', 'both'):
            results['choice'] = choice_experiment(seed)
        if args.mode in ('movement', 'both'):
            results['movement'] = movement_experiment(seed)
        if args.mode == 'graph':
            results['reward_graph'] = reward_graph_experiment(seed)
        print(json.dumps(results), flush=True)


if __name__ == '__main__':
    main()
