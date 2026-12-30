"""Run a disposable playground probe with python -m ops.study_probe.

Run the same seed on each revision. Only the evaluator below reads crop
stages and produce. No resident volume, network, or checkpoint is needed.
"""
import argparse
import asyncio
from collections import Counter
import json
import sqlite3

from pattern_lab import body, farm, playground
from pattern_lab.resident import check_decision
from pattern_lab.resident_worker import Student


async def probe(seed, steps, senses='off'):
    db = sqlite3.connect(':memory:')
    kev = Student(db, 'relational', discover=True, mixture='active')
    kev.engine.decisions.rng.seed(seed)
    kev.explorer.delayed.mode = 'active'
    kev.explorer.senses = senses
    state = playground.create()
    farm.install(state, 0)
    state['farm']['observed_only'] = True
    body.garden(state, 0, 'restricted', 0)
    world = playground.Playground(state)
    totals = Counter()
    harvests = []
    await kev.engine.start()
    try:
        for i in range(steps):
            now = 2. * i
            world.advance(now)
            inputs = world.observation(extended=senses != 'off')
            decision = await kev.decide(inputs, [now, now])
            control = check_decision(decision, inputs['actions'], inputs['sensors'])
            report = decision['study']
            totals[report['activity']] += 1
            totals['attempted'] += report['status'] == 'attempted'
            totals['ripe_choices'] += 'harvest' in inputs['actions'] and 'stage/ripe' in inputs['symbols']
            predicted = next((mean for slot, mean, _ in report['numeric'] if slot == 3), None)
            effect = world.act(control)
            totals['zero_energy'] += inputs['sensors'][3] == 0
            totals['lifts'] += int(control == 'take')
            totals['lifted'] += int(control == 'take' and bool(effect))
            totals['experiments'] += int('experiment' in decision.get('opportunity', {}))
            await kev.experience(effect, task='goal' in inputs, success=state['delivery'])
            if state['delivery'] is not None:
                totals['deliveries'] += 1
                totals['delivered'] += state['delivery']
            if control == 'harvest':
                crop = state['farm']['last']
                totals['harvests'] += 1
                totals['productive'] += crop['produce'] > 0
                harvests.append(dict(step=i+1, age=crop['age'], stage=crop['stage'],
                                     forecast=predicted, produce=crop['produce']))
        return dict(seed=seed, steps=steps, senses=senses, totals=totals, servings=state['body']['servings'],
                    harvests=harvests)
    finally:
        await kev.engine.stop()
        db.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--steps', type=int, default=240)
    parser.add_argument('--seed', type=int, default=0)
    parser.add_argument('--senses', choices=['off','shadow','active'], default='off')
    args = parser.parse_args()
    print(json.dumps(asyncio.run(probe(args.seed, args.steps, args.senses))))
