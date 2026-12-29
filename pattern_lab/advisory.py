"""Bounded, prospective advice. Only the central planner selects controls."""
import math
import random

from .live_features import identity


WINDOWS = (2, 8, 24, 64)


def evolve(graph, start, budget, seed):
    """Compare short action sequences on the planner's read-only search graph.

    Genes are actions, not states. Keep only transitions actually observed at
    the simulated state. Unknown probability mass has zero continuation.
    """
    if budget < 4 or not graph.get(start):
        return {}
    rng = random.Random(seed)
    width, depth = min(12, budget), min(8, 1 + math.isqrt(budget))
    roots = sorted(graph[start])
    if len(roots) > width:
        roots = rng.sample(roots, width)

    def rollout(genes, mutation=None):
        state, value, mass = start, 0., 1.
        path, seen = [], set()
        for i in range(depth):
            choices = graph.get(state)
            if not choices or state in seen:
                break
            seen.add(state)
            action = genes[i] if i < len(genes) else None
            if action not in choices or i == mutation:
                pool = sorted(choices)
                if i == mutation and len(pool) > 1 and action in pool:
                    pool.remove(action)
                action = rng.choice(pool)
            move = choices[action]
            path.append(action)
            value += mass * (move['terminal'] or 0.)
            edges = move['outcomes']
            if not edges:
                break
            state = max(edges, key=edges.get)
            mass *= edges[state]
        return max(-1., min(1., value)), tuple(path)

    population = [rollout([action]) for action in roots]
    best = {}
    for generation in range(3):
        ranked = sorted(set(population), reverse=True)
        for value, path in ranked:
            if len(path) > 1 and value and (path[0] not in best or value > best[path[0]][0]):
                best[path[0]] = (value, path)
        if generation == 2:
            break
        elite = ranked[:max(1, width//3)]
        population = list(elite)
        while len(population) < width:
            left, right = rng.choice(elite)[1], rng.choice(ranked)[1]
            split = rng.randint(1, len(left))
            population.append(rollout(left[:split] + right[split:], rng.randrange(1, depth)))
    return best


class Adviser:
    """Compare frozen forecasts by task, including a no-history baseline."""

    def __init__(self, db):
        self.db = db
        db.executescript("""
            CREATE TABLE IF NOT EXISTS context_evidence (
                task TEXT, action TEXT, cue TEXT, mass REAL, total REAL, last INTEGER,
                PRIMARY KEY(task,action,cue)) WITHOUT ROWID;
            CREATE INDEX IF NOT EXISTS context_old ON context_evidence(last);
            CREATE TABLE IF NOT EXISTS context_trials (
                task TEXT, span INTEGER, mass REAL, gain REAL, recent REAL, paired REAL, uses INTEGER,
                PRIMARY KEY(task,span)) WITHOUT ROWID;
            CREATE TABLE IF NOT EXISTS action_changes (
                task TEXT, scene TEXT, action TEXT, trials INTEGER, changes INTEGER, last INTEGER,
                PRIMARY KEY(task,scene,action)) WITHOUT ROWID;
            CREATE INDEX IF NOT EXISTS action_old ON action_changes(last);
        """)

    def ratings(self, task):
        return {span: (mass, gain, recent, paired)
                for span, mass, gain, recent, paired in self.db.execute(
                    'SELECT span,mass,gain,recent,paired FROM context_trials WHERE task=?', (task,))}

    @staticmethod
    def preferred(ratings, available):
        # A wider window must beat both no history and the next smaller
        # window on the same decisions. Charge a small cost for added memory.
        options = [(min(gain/(mass+2), recent) - .001*math.log2(span), -span)
                   for span, (mass, gain, recent, paired) in ratings.items()
                   if span in available and mass >= 3 and paired > 0]
        return -max([(0., 0), *options])[1]

    def prepare(self, item, scope, previous, inferred):
        task = identity([item['stream'], scope])
        symbols = [s for s in item.get('symbols') or () if s not in inferred]
        scene = identity([item.get('image'), item.get('text'), symbols,
                          item.get('sensors'), sorted(item['actions'])])
        old = (previous or {}).get('context_tail', [])
        if item.get('reset_context') or (previous or {}).get('scope') != scope:
            old = []
        if old:
            # A change is an observation, not proof that the control caused it.
            before, action = old[-1]
            self.db.execute("""INSERT INTO action_changes VALUES(?,?,?,1,?,?)
                ON CONFLICT(task,scene,action) DO UPDATE SET trials=trials+1,
                changes=changes+excluded.changes,last=excluded.last""",
                            (task, before, action, int(before != scene), item['tick']))
        if item['tick'] % 64 == 0:
            for table in ('context_evidence', 'action_changes'):
                self.db.execute(f'DELETE FROM {table} WHERE last<?', (item['tick']-8192,))
        changes = {a: (n, changed) for a, n, changed in self.db.execute(
            'SELECT action,trials,changes FROM action_changes WHERE task=? AND scene=?',
            (task, scene))}
        # Give every window the same current observations. Individual
        # symbols can recur even when the full image or sensors change.
        visible = [scene, *(identity(['symbol', s]) for s in sorted(set(symbols))[:24])]
        # One cue per observed (scene, action, lag band), regardless of how
        # often a step repeats inside a band. Always retain the oldest step.
        cues = {}
        for age, pair in enumerate(reversed(old), 1):
            if age <= 4 or age == len(old) or age % 4 == 0 or age & (age-1) == 0:
                cues.setdefault(identity([pair, age.bit_length()]), age)
        return dict(task=task, scene=scene, history=old, changes=changes, cues=cues, visible=visible,
                    ratings=self.ratings(task), tick=item['tick'], goal=bool(item.get('goal')))

    def advise(self, context, scores, graph, state, budget, active, repeats):
        task, cues, ratings = context['task'], context['cues'], context['ratings']
        depth = len(context['history'])
        available = [width for lower, width in zip((0, *WINDOWS), WINDOWS) if depth > lower]
        span = self.preferred(ratings, available)
        candidates = evolve(graph, state, budget, context['tick']) if context['goal'] else {}
        keys = ['', *context['visible'], *cues]
        marks = ','.join('?' for _ in keys)
        for action, row in scores.items():
            estimates = {cue:(n,total) for cue,n,total in self.db.execute(
                f"""SELECT cue,mass,total FROM context_evidence
                    WHERE task=? AND action=? AND cue IN ({marks})""", (task, action, *keys))}
            count, total = estimates.get('', (0., 0.))
            prior = total/(count+1)
            numerator, denominator = prior, 1.
            for cue in context['visible']:
                if cue in estimates:
                    mass, value = estimates[cue]
                    weight = mass/(1+mass)
                    numerator += weight * (prior+value)/(1+mass)
                    denominator += weight
            base = numerator/denominator
            forecasts = {}
            omission = {}
            numerator, denominator = base, 1.
            lower = 0
            for width in available:
                for cue, age in cues.items():
                    if not lower < age <= width or cue not in estimates:
                        continue
                    mass, value = estimates[cue]
                    weight = mass/(1+mass)
                    if age == depth:
                        # Cues are ordered newest first. Exclude the oldest
                        # distinct cue to measure its added predictive value.
                        omission[str(width)] = numerator/denominator
                    numerator += weight * (base+value)/(1+mass)
                    denominator += weight
                forecasts[str(width)] = numerator/denominator
                lower = width
            selected = span
            delta = forecasts.get(str(selected), base)-base
            note = dict(task=task, base=base, forecasts=forecasts, selected=selected,
                        cues=keys[1:], goal=context['goal'], omission=omission)
            if action in candidates:
                prediction, path = candidates[action]
                note.update(path=path, estimate=prediction, reference=row['completion'])
                mass, gain, recent, _ = ratings.get(-1, (0., 0., 0., 0.))
                if mass >= 3 and min(gain,recent) > 0:
                    delta += prediction-row['completion']
                    note['used_path'] = True
            n, changes = context['changes'].get(action, (0, 0))
            note.update(seen=n, changed=changes)
            # Only discount the exploration component of an unassigned
            # choice. A necessary wait or a successful control keeps its value.
            pressure = 0.
            if not context['goal'] and len(scores) > 1:
                unchanged = (n-changes)/(n+2) if n >= 3 else 0.
                pressure = min(.35, .15*unchanged + .25*repeats.get(action, 0.))
            adjustment = .15*math.tanh(delta) - pressure*max(0., min(1., row['exploration']))
            note['adjustment'] = adjustment if active else 0.
            row['score'] += note['adjustment']
            row['advice'] = note

    def settle(self, note, action, outcome, tick, mass):
        if not note or mass <= 0:
            return
        task, base = note['task'], note['base']
        for cue in ('', *note['cues']):
            self.db.execute("""INSERT INTO context_evidence VALUES(?,?,?,?,?,?)
                ON CONFLICT(task,action,cue) DO UPDATE SET mass=mass+excluded.mass,
                total=total+excluded.total,last=max(last,excluded.last)""",
                            (task, action, cue, mass, mass*outcome, tick))
        comparisons = []
        shorter = base
        for width in WINDOWS:
            key = str(width)
            if key not in note['forecasts']:
                break
            estimate = note['forecasts'][key]
            comparisons.append((width, base, shorter, estimate, note['selected'] == width))
            if key in note['omission']:
                omitted = note['omission'][key]
                comparisons.append((-width, omitted, omitted, estimate, False))
            shorter = estimate
        if 'path' in note:
            reference = note['reference']
            comparisons.append((-1, reference, reference, note['estimate'], note.get('used_path', False)))
        for width, reference, shorter, estimate, used in comparisons:
            loss = (estimate-outcome)**2
            gain = (reference-outcome)**2 - loss
            paired = (shorter-outcome)**2 - loss
            rate = 1-.95**mass
            self.db.execute("""INSERT INTO context_trials VALUES(?,?,?,?,?,?,?)
                ON CONFLICT(task,span) DO UPDATE SET mass=mass+excluded.mass,
                gain=gain+excluded.gain,recent=recent*(1-?)+excluded.recent,
                paired=paired+excluded.paired,uses=uses+excluded.uses""",
                            (task, width, mass, mass*gain, rate*gain, mass*paired,
                             int(used and note['adjustment'] != 0), rate))

    def summary(self):
        return [dict(task=task[:12], span=span, mass=mass, gain=gain/mass, recent=recent,
                     paired=paired/mass, uses=uses)
                for task, span, mass, gain, recent, paired, uses in self.db.execute(
                    'SELECT * FROM context_trials ORDER BY mass DESC,task,span LIMIT 64') if mass > 0]
