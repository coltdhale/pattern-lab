"""Calibrate anonymous arithmetic channels and test a numerical lock in the challenge room."""
import argparse
from collections import Counter
from dataclasses import asdict
import json
import random

from examples.integrated_challenge import Agent, episode
from pattern_lab.challenge_world import ChallengeWorld
from pattern_lab.relation_graph import ContextualReadout, RelationGraph
from pattern_lab.relation_search import ExpressionSearch
from pattern_lab.relations import Value


def panel(rng, ports, magnitude):
    values = [rng.choice((-1, 1)) * rng.randint(1, magnitude) for _ in ports]
    t, a, b, c, u, h = values
    product = a * b
    ratio = a / c
    subtotal = product + ratio
    offset = subtotal + u
    scaled = t * offset
    readings = (product, ratio, subtotal, offset, scaled, scaled * h)
    inputs = {p: Value('scalar', '', '', v) for p, v in zip(ports, values)}
    return inputs, readings


def calibrate(seed, ports, *, intermediate=True):
    rng = random.Random(seed)
    graph = RelationGraph()
    for stage in range(6) if intermediate else (5,):
        name = f'r{stage}'
        search = ExpressionSearch(graph, ports, name)
        for _ in range(96):
            inputs, readings = panel(rng, ports, 12)
            search.issue(inputs)
            search.resolve(Value('scalar', '', '', readings[stage]))
            if name in graph.definitions:
                break
    return graph


class LockedRoom(ChallengeWorld):
    """The room requests a numeric payload when the agent attempts object selection."""

    def __init__(self, seed, ports, submit, requests=None, **layout):
        super().__init__(seed, **layout)
        self.ports = ports
        self.submit = submit
        self.requests = requests

    def reset(self, seed):
        self.inputs, readings = panel(random.Random(seed + 70000000), self.ports, 90)
        self.context = None
        if self.requests:
            self.context, stage = random.Random(seed + 91000000).choice(self.requests)
            self.answer = readings[stage]
        else:
            self.answer = readings[-1]
        self.attempts = 0
        self.rejected = False
        return super().reset(seed)

    def step(self, action):
        if self.selecting and action in ('left', 'right'):
            self.attempts += 1
            if self.submit(self.context, self.inputs) != self.answer:
                self.rejected = self.done = True
                self.steps += 1
                return self.observe('lock rejected'), -1., True
        return super().step(action)


def reader(graph, disabled=()):
    def submit(context, inputs):
        if 'r5' in graph.definitions:
            return graph.evaluate('r5', inputs, disabled)[0].data
        return None
    return submit


def fit_readout(graph, requests, ports, seed):
    rng = random.Random(seed)
    router = ContextualReadout(graph)
    for _ in range(128):
        context, stage = rng.choice(requests)
        inputs, readings = panel(rng, ports, 12)
        router.observe(context, inputs, Value('scalar', '', '', readings[stage]))
    return router


def run(seed, training=1000, block=40, routed=False):
    ports = random.Random(seed).sample(list('abcdefghijklmnop'), 6)
    graph = calibrate(seed, ports)
    final_only = calibrate(seed, ports, intermediate=False)
    submit = reader(graph)
    disabled_submit = reader(graph, ('r0',))
    final_submit = reader(final_only)
    requests = None
    selections = {}
    if routed:
        # Only the evaluator uses stage indices to supply calibration outcomes.
        requests = list(zip(random.Random(seed).sample(range(10000), 3), (1, 3, 5)))
        router = fit_readout(graph, requests, ports, seed + 10)
        restricted = fit_readout(final_only, requests, ports, seed + 10)
        submit = lambda cue, x: router.predict(cue, x).data
        disabled_submit = lambda cue, x: router.predict(cue, x, ('r0',)).data
        final_submit = lambda cue, x: restricted.predict(cue, x).data
        selections = {cue: router.select(cue) for cue, _ in requests}
    rng = random.Random(seed + 900000)
    probes = Counter()
    for _ in range(100):
        inputs, readings = panel(rng, ports, 90)
        cue, stage = rng.choice(requests) if requests else (None, -1)
        probes.update(correct=submit(cue, inputs) == readings[stage],
                      disabled_correct=disabled_submit(cue, inputs) == readings[stage],
                      final_only_correct=final_submit(cue, inputs) == readings[stage])
    agent = Agent(seed, 'planner')
    rows = {}
    traces = {}
    def batch(name, world, start, count, learn):
        counts = Counter()
        for i in range(count):
            result = episode(world, agent, start + i, learn, trace=i == 0)
            counts.update(episodes=1, successes=result['success'], doors=result['reached_door'],
                          acquisitions=result['acquired'], steps=result['steps'],
                          lock_attempts=world.attempts, rejected=world.rejected)
            if i == 0 and seed == 420:
                traces[name] = dict(transitions=result['trace'], panel={p:v.data for p,v in world.inputs.items()},
                                    submitted=world.submit(world.context, world.inputs) if world.attempts else None,
                                    expected=world.answer, context=world.context)
        rows[name] = dict(counts)
    try:
        source = LockedRoom(seed, ports, submit, requests)
        start = seed * 100000
        batch('training', source, start, training, True)
        batch('source', source, start + training, block, False)
        layout = dict(reverse=True, width=7, swap=True)
        target = LockedRoom(seed, ports, submit, requests, **layout)
        batch('transfer_before', target, start + 2000, block, False)
        batch('adapt', target, start + 3000, block, True)
        for name, predictor in [('transfer_after', submit), ('disabled', disabled_submit),
                                ('final_only', final_submit)]:
            batch(name, LockedRoom(seed, ports, predictor, requests, **layout), start + 2000, block, False)
        return dict(seed=seed, definitions=[asdict(d) for d in graph.definitions.values()],
                    final_only=list(final_only.definitions), probes=dict(probes), selections=selections, counts=rows, traces=traces)
    finally:
        agent.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--first', type=int, default=420)
    parser.add_argument('--seeds', type=int, default=24)
    parser.add_argument("--routed", action="store_true")
    args = parser.parse_args()
    for seed in range(args.first, args.first + args.seeds):
        print(json.dumps(run(seed, routed=args.routed)), flush=True)
