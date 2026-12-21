"""Measure how a local action reversal affects another observed context."""
import json
from pattern_lab.transition_policy import TransitionPolicy


def run(share, scoped=False):
    policy = TransitionPolicy(('a', 'b'), 7, share=share, scoped=scoped)
    for context in ('room1', 'room2'):
        for position in (1, 2, 3):
            state = (position, context)
            policy.observe(state, 'a', 0, (position + 1, context))
            policy.observe(state, 'b', 0, (position - 1, context))
    # Only room1 changes. Room2 remains as originally observed.
    policy.observe((2, 'room1'), 'a', 0, (1, 'room1'))
    expected = {(position, context, action): (position + delta, context)
                for context in ('room1', 'room2')
                for position in (1, 2, 3)
                for action, delta in (('a', 1), ('b', -1))}
    for position in (1, 2, 3):
        expected[position, 'room1', 'a'] = (position - 1, 'room1')
        expected[position, 'room1', 'b'] = (position + 1, 'room1')
    return {context: sum(policy.edges[(position, context), action] == target
                         for (position, ctx, action), target in expected.items()
                         if ctx == context)
            for context in ('room1', 'room2')}


if __name__ == '__main__':
    print(json.dumps({'shared_corrections': run(True), 'local_corrections': run(False),
                      'scoped': run(True, scoped=True)},
                     indent=2))
