"""Compare continuing and fresh arithmetic learners on unannounced changes."""
import json
import random
from unittest.mock import patch
from pattern_lab.relations import apply
from examples.depth_two_control import DepthTwoControl
from pattern_lab.continual_relations import ContinualRelations
from pattern_lab.relations import Value


def run(seed):
    tally = [0]
    def counted(*args):
        tally[0] += 1
        return apply(*args)
    with patch('pattern_lab.relation_search.apply', counted), patch('pattern_lab.relation_graph.apply', counted):
        return evaluate(seed, tally)


def evaluate(seed, tally):
    rng = random.Random(seed)
    ports = [str(i) for i in rng.sample(range(1000), 6)]
    number = lambda n: Value('scalar', 'items', '', n)
    def sample(lo, hi):
        return {p: number(rng.randint(lo, hi)) for p in ports}
    def target(inputs, phase):
        a,b,c,d,e,_ = [inputs[p].data for p in ports]
        return number((a+b, c-(a+b), d-e, a-b, a+b)[phase])
    continuing = ContinualRelations(ports)
    rows = []
    for phase in range(5):
        fresh = ContinualRelations(ports)
        control = DepthTwoControl(ports) if phase == 1 else None
        ctrl_online = ctrl_frozen = 0
        counts = {k: dict(correct=0, frozen=0, primitive_calls=0, first_streak=None, streak=0)
                  for k in ('continuing', 'fresh')}
        arms = dict(continuing=continuing, fresh=fresh)
        for i in range(96):
            inputs = sample(-12, 12)
            if control:
                observed = target(inputs, phase).data
                ctrl_online += control.predict(inputs) == observed
                control.observe(inputs, observed)
            for k, agent in arms.items():
                before = tally[0]
                pred = agent.issue(inputs)
                observed = target(inputs, phase)
                hit = pred == observed
                row = counts[k]
                row['correct'] += hit
                row['streak'] = row['streak']+1 if hit else 0
                if row['streak'] == 8 and row['first_streak'] is None:
                    row['first_streak'] = i+1
                agent.resolve(observed)
                row['primitive_calls'] += tally[0]-before
        for _ in range(64):
            inputs = sample(20, 80)
            if control:
                ctrl_frozen += control.predict(inputs) == target(inputs, phase).data
            for k, agent in arms.items():
                before = tally[0]
                counts[k]['frozen'] += agent.predict(inputs) == target(inputs, phase)
                counts[k]['primitive_calls'] += tally[0]-before
        rows.append(dict(depth_two=dict(correct=ctrl_online, frozen=ctrl_frozen, evaluations=control.evaluations) if control else None, scores=counts, active=continuing.active, definitions=len(continuing.graph.definitions)))
    return dict(seed=seed, blocks=rows)


if __name__ == '__main__':
    print(json.dumps([run(seed) for seed in range(280,300)], indent=2))
