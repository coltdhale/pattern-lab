"""Prospective confirmation and failure to promote after a rule changes."""
import json
import random
import sqlite3

from pattern_lab.relations import Value
from pattern_lab.relation_session import RelationSession


def value(number):
    return Value('scalar', 'items', '', number)


def run(seed, switch=False):
    rng = random.Random(seed)
    db = sqlite3.connect(':memory:')
    session = RelationSession(db, 'experiment')
    first_confirmation = None
    nominated_at = None
    first_active = None
    confirmation_wrong = 0
    for i in range(100):
        a, b = rng.randint(-10, 10), rng.randint(-10, 10)
        phase = session.status()['phase']
        pred = session.issue(str(i), value(a), value(b))
        target = a-b if switch and phase == 'confirm' else a+b
        if phase == 'confirm' and switch:
            confirmation_wrong += 1
        session.resolve(str(i), value(target))
        current = session.status()['phase']
        if nominated_at is None and current == 'confirm':
            nominated_at = i + 1
        if phase == 'confirm' and current != 'confirm' and first_confirmation is None:
            first_confirmation = current
        if first_active is None and current == 'active':
            first_active = i + 1

    # Frozen evaluation, using stored selected formula directly.
    selected = session.status()['selected']
    from pattern_lab.relations import apply
    correct = 0
    for _ in range(100):
        a, b = rng.randrange(11, 21), rng.randrange(-20, -10)
        if selected:
            correct += apply(selected, value(a), value(b)).data == a+b
    db.close()
    return dict(seed=seed, switch=switch, nominated_at=nominated_at,
                first_active=first_active, first_confirmation=first_confirmation, selected=selected, frozen_correct=correct,
                conflicting_confirmation_events=confirmation_wrong)


if __name__ == '__main__':
    print(json.dumps([run(seed, change) for change in (False, True)
                      for seed in range(200, 220)], indent=2))
