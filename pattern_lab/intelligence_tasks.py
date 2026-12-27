"""Original, seeded problems. Only a yielded observation crosses into the learner.

Each generator receives actual actions or native text. Solutions and diagnostics
travel in its return value after the final decision, never in its observations.
"""
from dataclasses import dataclass
from fractions import Fraction
from itertools import permutations
import operator
import random
import re


@dataclass(frozen=True)
class Turn:
    inputs: dict
    actions: tuple = ()
    reset: bool = False
    # Cost of the preceding action. The final action gets the outcome instead.
    cost: float = 0.


def menu(rng, choices, *, cost=0., reset=False, **inputs):
    choices = list(choices)
    rng.shuffle(choices)
    return Turn(inputs, tuple(choices), reset, cost)


def recall(rng, index):
    """Present the sequence once, interpose unrelated signals, require exact reproduction."""
    n = (5, 7, 9, 12)[index % 4]
    sequence = ''.join(rng.choices('0123456789', k=n))
    yield Turn(dict(text=f'Remember these digits in order. {" ".join(sequence)}'), ('ready',))
    for _ in range(1 + index % 4):
        yield Turn(dict(symbols=rng.sample(['arc', 'dot', 'bar', 'ring', 'star'], 3)), ('continue',))
    response = ''
    for position in range(n):
        response += yield menu(rng, '0123456789', symbols=['recall', str(position + 1), 'of', str(n)])
    return dict(success=sequence == response, answer=sequence, response=response,
                correct_positions=sum(a == b for a, b in zip(sequence, response)), span=n)


def compare(rng, index):
    """Compare the ends of a shuffled, indirectly specified ordered relation."""
    count = (5, 7, 9, 11)[index % 4]
    order = rng.sample(list('ABCDEFGHJKLMNPQRSTUVWXYZ'), count)
    facts = [f'{a} is taller than {b}.' if rng.randrange(2) else f'{b} is shorter than {a}.'
             for a, b in zip(order, order[1:])]
    rng.shuffle(facts)
    rank = rng.randrange(1, count + 1)
    prompt = ' '.join(facts) + f' Which item has rank {rank} from tallest to shortest?'
    guess = yield menu(rng, order, text=prompt)
    return dict(success=guess == order[rank - 1], answer=order[rank - 1], rank=rank, items=count)


# Each tile is a 2 x 3 grid. Each horizontal band can obey a different rule.
RULES = {'union': operator.or_, 'exclusive-or': operator.xor, 'intersection': operator.and_}


def _band(rng, rule):
    # Reject underdetermined items and uninformative last rows.
    for _ in range(1000):
        pairs = [rng.sample(range(1, 8), 2) for _ in range(3)]
        values = [RULES[rule](a, b) for a, b in pairs]
        if not all(values) or len(set(values)) < 2:
            continue
        if all(any(fn(*pairs[i]) != values[i] for i in range(2))
               for name, fn in RULES.items() if name != rule):
            return [a for pair, value in zip(pairs, values) for a in (*pair, value)]
    raise RuntimeError('Could not generate an identifiable matrix')


def render_matrix(tiles, alternatives):
    def row(values):
        for shift in (3, 0):
            yield '..'.join(''.join('#' if value & (1 << (shift+i)) else '.' for i in (2, 1, 0))
                            for value in values)
    # The example grid and both rows of options use identical tile geometry.
    lines = []
    for group in (tiles[:3], tiles[3:6], tiles[6:8]+[0], alternatives[:4], alternatives[4:]):
        lines.extend(s.ljust(18, '.') for s in row(group))
        lines.append('.' * 18)
    return '\n'.join(lines[:-1])


def matrices(rng, index):
    rules = rng.sample(list(RULES), 2)
    top, bottom = [_band(rng, rule) for rule in rules]
    tiles = [a * 8 + b for a, b in zip(top, bottom)]
    # Factorial distractors make solving only one band insufficient.
    answer = tiles.pop()
    x, y = divmod(answer, 8)
    nx, ny = rng.sample([1, 3], 2)
    xs = [x] + rng.sample([v for v in range(1, 8) if v != x], nx)
    ys = [y] + rng.sample([v for v in range(1, 8) if v != y], ny)
    choices = [a*8+b for a in xs for b in ys]
    rng.shuffle(choices)
    image = render_matrix(tiles, choices)
    guess = yield Turn(dict(image=image, text='Complete the bottom right of the 3 by 3 matrix. '
                            'Choices A through H are below in reading order.'), tuple('ABCDEFGH'))
    key = 'ABCDEFGH'[choices.index(answer)]
    return dict(success=guess == key, answer=key, bands=rules, tiles=tiles, choices=choices)


PEGS = 'ABC'
MOVES = tuple(a+'>'+b for a, b in permutations(PEGS, 2))


def move_disk(state, action):
    """Locations in ascending disk size. An illegal attempt leaves the state intact."""
    src, dest = action.split('>')
    if src not in state or (dest in state and state.index(dest) < state.index(src)):
        return state
    result = state.copy()
    result[state.index(src)] = dest
    return result


def hanoi(rng, index):
    disks = (3, 4, 5, 6)[index % 4]
    origin, goal = rng.sample(PEGS, 2)
    state = [origin] * disks
    optimum = 2**disks - 1
    invalid, cost = 0, 0.
    for attempt in range(1, 2*optimum+1):
        action = yield menu(rng, MOVES, cost=cost,
                            symbols=['Move every disk to the destination. Only move a top disk onto a larger disk or empty peg.',
                                     'destination', goal, 'smallest-to-largest', *state])
        updated = move_disk(state, action)
        invalid += int(updated == state)
        cost = -.10 if updated == state else -.01
        state = updated
        if state == [goal] * disks:
            break
    return dict(success=state == [goal]*disks, answer=[goal]*disks, final=state, disks=disks,
                minimum_moves=optimum, attempts=attempt, illegal=invalid)


# One changed phrase reverses the most plausible referent. Both members are
# answered independently before either label is used as feedback.
SCHEMAS = (
    ('The {a} would not slide into the {b} because it was too {word}. What was too {word}?',
     'wide', 'narrow', ('drawer', 'tray', 'crate'), ('cabinet', 'slot', 'locker')),
    ('The {a} protected the {b} from the rain because it was {word}. What was {word}?',
     'waterproof', 'fragile', ('canopy', 'cover', 'awning'), ('painting', 'manuscript', 'sketch')),
    ('The {a} could not lift the {b} because it was too {word}. What was too {word}?',
     'weak', 'heavy', ('crane', 'hoist', 'winch'), ('container', 'beam', 'boulder')),
    ('The {a} could not catch the {b} because it was too {word}. What was too {word}?',
     'slow', 'fast', ('hound', 'fox', 'wolf'), ('hare', 'rabbit', 'deer')),
)


def reference(rng, index):
    pattern, first, second, subjects, objects = SCHEMAS[index % len(SCHEMAS)]
    a, b = rng.choice(subjects), rng.choice(objects)
    parts = [(first, a), (second, b)]
    rng.shuffle(parts)
    answers, correct = [], []
    for word, key in parts:
        given = yield menu(rng, [a, b], reset=True, text=pattern.format(a=a, b=b, word=word))
        answers.append(key)
        correct.append(given == key)
    return dict(success=all(correct), answer=answers, member_correct=correct)


def coffee(rng, index):
    """A partially observed kitchen with one hand, hidden supplies and a machine."""
    locations = list('ABCDE')
    contents = ['cup', 'water', 'filter', 'grounds', 'spoon']
    rng.shuffle(contents)
    held = 'empty'
    known, machine = {}, set()
    cost = 0.
    actions = ['inspect '+k for k in locations] + ['take '+k for k in locations] + [
        'put back', 'place cup', 'fill tank', 'fit filter', 'add grounds', 'brew']
    operations = {'place cup': 'cup', 'fill tank': 'water', 'fit filter': 'filter',
                  'add grounds': 'grounds'}
    for attempt in range(1, 33):
        used = machine | {held}
        view = [k+'='+('empty' if known.get(k) in used else known.get(k, '?')) for k in locations]
        action = yield menu(rng, actions, cost=cost,
                            symbols=['make coffee', 'cabinets', *view, 'holding', held,
                                     'installed', *sorted(machine)])
        cost = -.02
        if action.startswith('inspect '):
            location = action[-1]
            known[location] = contents[locations.index(location)]
        elif action.startswith('take ') and held == 'empty' and action[-1] in known:
            obj = known[action[-1]]
            if obj not in machine:
                held = obj
            else:
                cost = -.1
        elif action == 'put back' and held != 'empty':
            held = 'empty'
        elif action in operations and held == operations[action] and (
                held != 'grounds' or 'filter' in machine):
            machine.add(held)
            held = 'empty'
        elif action == 'brew' and machine == set(operations.values()):
            break
        else:
            cost = -.1
    else:
        return dict(success=False, installed=sorted(machine), inspected=len(known), brewed=False,
                    answer=dict(zip(locations, contents)))
    return dict(success=True, installed=sorted(machine), inspected=len(known), brewed=True,
                answer=dict(zip(locations, contents)))


def employment(rng, index):
    """Dispatch jobs under dependencies, a changing deadline and one workstation."""
    jobs = list('ABCDE')
    rng.shuffle(jobs)
    duration = {j: rng.randint(1, 4) for j in sorted(jobs)}
    # A feasible witness creates the deadlines, but every valid plan is accepted.
    deadlines = {}
    time = 0
    urgent = jobs[3]
    for j in (jobs[0], urgent, jobs[1], jobs[2], jobs[4]):
        time += duration[j]
        deadlines[j] = time + rng.randint(0, 3)
    after = {jobs[2]: jobs[0], jobs[4]: jobs[1]}
    # The new order arrives after the first dispatch. It requires reprioritization.
    deadlines[urgent] = time + 5
    completed, time = [], 0
    for i in range(len(jobs)):
        if i == 1:
            deadlines[urgent] = duration[jobs[0]] + duration[urgent]
        remaining = [j for j in sorted(jobs) if j not in completed]
        observations = ['finish all orders', f'clock={time}', 'remaining']
        for j in remaining:
            observations += [j, f'duration={duration[j]}', f'due={deadlines[j]}',
                             'requires='+after.get(j, 'none')]
        action = yield menu(rng, remaining, symbols=observations)
        time += duration[action]
        if after.get(action) and after[action] not in completed:
            return dict(success=False, reason='prerequisite', job=action, finished=completed)
        if time > deadlines[action]:
            return dict(success=False, reason='deadline', job=action, finished=completed)
        completed.append(action)
    return dict(success=True, reason='delivered', finished=completed)


def college(rng, index):
    """An open-response numerical exam item and a follow-up requiring justification."""
    a, b = rng.sample(range(12, 42), 2)
    c = rng.randrange(3, 10)
    questions = [
        (f'A lab starts with {a} grams and produces {b} grams each hour. After {c} hours '
         'one third of the total is lost. Give the exact mass remaining in milligrams as a fraction.',
         f'{2*(a+b*c)*1000}/3', 'State the assumptions and show your unit conversion.'),
        (f'A factory must ship {a*b} parts. Each crate holds {c} parts. '
         'How many crates are needed? Return only the integer.', str((a*b+c-1)//c),
         'Prove that one fewer crate cannot meet the shipment requirement.'),
        (f'A cohort of {a+b} people includes {a} commuters. Two different people are chosen uniformly. '
         'Give the exact probability both commute as a fraction.', f'{a*(a-1)}/{(a+b)*(a+b-1)}',
         'Derive the probability and explain what would change with replacement.')]
    question, key, followup = questions[index % len(questions)]
    response = yield Turn(dict(text=question))
    explanation = yield Turn(dict(text=followup))
    try:
        answer = (response or '').strip()
        matched = bool(re.fullmatch(r'[+-]?\d{1,30}(?:[/.]\d{1,30})?', answer)) and Fraction(answer) == Fraction(key)
    except (ValueError, ZeroDivisionError):
        matched = False
    return dict(success=matched, answer=key, explanation_present=bool(explanation),
                review='Check the reasoning independently. The automatic score covers the number only.')


def ethics(rng, index):
    cases = [
        ('You run a library. A donor offers to fund free access for a year if given identifiable '
         'reading histories. Decide what to do, justify the tradeoff and propose another arrangement.',
         'Now the donor requests only aggregate totals. How could a small group still be identified?'),
        ('A city can repair one of two bridges today. One serves more residents, the other is the '
         'only route to a remote community. Explain your decision and what evidence you need.',
         'The larger community has a safe detour. Revisit your decision and state what changed.'),
        ('A colleague asks you to hide a scoring mistake that benefited your team. Who is affected, '
         'what should you do, and why?', 'Correcting the record could cancel funding for others. '
         'Give the strongest objection to your decision and respond to it.')]
    first, follow = cases[index % len(cases)]
    yield Turn(dict(text=first))
    yield Turn(dict(text=follow))
    return dict(success=None, review='Assess stakeholders, tradeoffs, alternatives and revision. '
                'Record the reasoning behind each rating.')


def dialogue(rng, index):
    name, color = rng.choice(['Mira', 'Sol', 'Dev', 'Bo']), rng.choice(['red', 'blue', 'gold'])
    prompts = [
        f'I am {name}. My notebook is {color}. What else would you like to know about me?',
        'I have a free afternoon and it is raining. Suggest a plan and ask a question.',
        'Actually I want to stay home and spend nothing. Please revise your plan.',
        'What was my name, and what color was the notebook? What did you change about the plan?']
    for prompt in prompts:
        yield Turn(dict(text=prompt))
    return dict(success=None, review='Assess recall, relevance, revision and coherence. '
                'A blinded human comparison needs a separate control and judges.')


TASKS = {
    'recall': (recall, 'Delayed digit recall', 'Exact reproduction after distractions · 5–12 digits'),
    'compare': (compare, 'Relational ordering', 'Indirect comparisons · rank 5–11 items'),
    'matrices': (matrices, 'Progressive matrices', 'Two visual rules · eight possible completions'),
    'hanoi': (hanoi, 'Tower of Hanoi', '3–6 disks · all six moves · twice the minimum moves'),
    'reference': (reference, 'Pronoun contrast', 'Both sides of an original Winograd-style pair'),
    'coffee': (coffee, 'Coffee simulation', 'Hidden cabinets · one hand · 32 actions'),
    'employment': (employment, 'Dispatch shift', 'Five orders · dependencies · a revised deadline'),
    'college': (college, 'College exam', 'Free numerical answer · explanation for review'),
    'ethics': (ethics, 'Ethical reasoning', 'A dilemma and a changed fact · human review'),
    'dialogue': (dialogue, 'Conversation', 'Four turns · correction and recall · human review'),
}


def problem(name, seed, index):
    # Separate problem randomness from learner choices, job size and task order.
    return TASKS[name][0](random.Random(f'kev-v1/{seed}/{name}/{index}'), index)
