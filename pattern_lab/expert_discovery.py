"""Consolidate recorded choices without manufacturing feedback."""
from itertools import combinations
import json
import math


def example(case, terms):
    return dict(decision=case['decision'], observed=sorted(terms.intersection(case['features'])),
                outcome=case['actual'], before=case['base'], after=case['mixed'])


def lesson(rows, features):
    """Keep a chronological sample spanning acquisition, surprises and near misses."""
    required = set(features)
    positive = [r for r in rows if required <= r['features']]
    other = [r for r in rows if not required <= r['features']]
    selected = [positive[0], positive[-1],
                max(positive, key=lambda r: abs(r['residual'])),
                min(positive, key=lambda r: r['actual']),
                max(positive, key=lambda r: r['actual'])]
    if other:
        selected.append(max(other, key=lambda r: (len(required & r['features']),
                                                   abs(r['actual']-positive[0]['actual']))))
    by_id = {r['decision']: example(r, required) for r in selected}
    return [by_id[k] for k in sorted(by_id)]


def candidates(rows, centre, parents):
    """Intersect occurrence bitsets. Prefer the least structure explaining the error.

    A parent can be a previous specialist, a pathway expanded into its stable
    leaves, or an individual firing. Hold out all subsequent real experience
    for admission. A window has already seen the labels it proposes from.
    """
    bitsets = {}
    for index, row in enumerate(rows):
        for feature in row['features']:
            bitsets[feature] = bitsets.get(feature, 0) | (1 << index)
    everyone = (1 << len(rows)) - 1
    values = [r['residual'] for r in rows]
    cache = {}

    def mean(mask):
        if mask not in cache:
            bits, total = mask, 0.
            while bits:
                index = (bits & -bits).bit_length()-1
                total += values[index]
                bits &= bits - 1
            cache[mask] = total / mask.bit_count()
        return cache[mask]

    def signature(members):
        mask = everyone
        for k in members:
            mask &= bitsets.get(k, 0)
        return mask

    base = mean(everyone)
    # A single changed relation can be useful even if no pair beats it.
    letters = [(frozenset([f]), bitsets[f], None) for f in sorted(centre['features'])
               if 2 <= bitsets[f].bit_count() < len(rows)]
    # Limit one pass, rotating the candidate context on each idle turn.
    letters.sort(key=lambda v: abs(mean(v[1]) - base) * math.sqrt(v[1].bit_count()), reverse=True)
    letters = letters[:32]
    for key, terms in parents:
        mask = signature(terms)
        if 2 <= mask.bit_count() < len(rows):
            letters.append((frozenset(terms), mask, key))
    proposals = {}

    def add(features, mask, controls, dependencies):
        count = mask.bit_count()
        if count < 2 or count == len(rows) or len(features) > 64:
            return
        value = mean(mask)
        contrast = min(abs(value-m) for m in [base, *controls])
        if contrast < 1e-8:
            return
        # The jointly active set has to say something beyond each part alone.
        merit = contrast**2 * count * (1 - count/len(rows)) / math.sqrt(len(features))
        key = tuple(sorted(features))
        record = dict(features=key, score=merit, hits=count, parents=sorted(set(dependencies)))
        previous = proposals.get(key)
        if previous is None or (len(record['parents']), merit) > (len(previous['parents']), previous['score']):
            proposals[key] = record

    for terms, mask, parent in letters:
        if parent is None:
            add(terms, mask, [], [])
        elif len(terms) > 2:
            # Revisit earlier explanations in light of later counterexamples.
            # Remove one constraint at a time, letting the smaller candidate
            # compete prospectively before assigning it any influence.
            reduced = terms
            reference = mean(mask)
            uncertainty = math.sqrt(sum((v-reference)**2 for i,v in enumerate(values)
                                        if mask & (1 << i))) / mask.bit_count()
            while len(reduced) > 1:
                trials = []
                for term in sorted(reduced):
                    subset = reduced - {term}
                    hits = signature(subset)
                    if hits != everyone and abs(mean(hits)-reference) <= uncertainty:
                        trials.append((hits.bit_count(), term, hits))
                if not trials:
                    break
                _, removed, hits = max(trials)
                reduced = reduced - {removed}
                add(reduced, hits, [], [])
    for (a, left, u), (b, right, v) in combinations(letters, 2):
        joint = left & right
        if joint != left and joint != right and joint.bit_count() >= 2:
            add(a | b, joint, [mean(left), mean(right)], [p for p in (u, v) if p])
    return sorted(proposals.values(), key=lambda p: (-p['score'], len(p['features']), p['features']))


class Consolidation:
    def __init__(self, pool):
        self.pool = pool
        self.db = pool.db

    def step(self):
        # Oldest first periodically gives quiet contexts a turn. Recycling
        # experience is useful for discovery only, never a second rating.
        item = self.db.execute("""SELECT n,scope,head,action FROM expert_cases
            WHERE done=0 ORDER BY importance DESC,n LIMIT 1""").fetchone()
        if item is None:
            return None
        if item[0] % 4 == 0:
            item = self.db.execute("""SELECT n,scope,head,action FROM expert_cases
                WHERE done=0 ORDER BY n LIMIT 1""").fetchone()
        n, scope, head, action = item
        self.db.execute('UPDATE expert_cases SET done=1 WHERE n=?', (n,))
        records = self.db.execute("""SELECT n,decision,terms,fired,actual,base,mixed
            FROM expert_cases WHERE scope=? AND head=? AND action=?
            ORDER BY n DESC LIMIT 128""", (scope, head, action))
        rows = [dict(n=i, decision=d, features=set(json.loads(features)), fired=json.loads(fired),
                     actual=y, base=b, mixed=m, residual=y-b)
                for i, d, features, fired, y, b, m in records]
        centre = next((r for r in rows if r['n'] == n), None)
        if len(rows) < 3 or not centre or not centre['features']:
            return None
        # Existing local pathways are candidate reusable parts too.
        parents = []
        for key in centre['fired']:
            entry = self.db.execute('SELECT terms FROM expert_keys WHERE signature=?', (key,)).fetchone()
            if entry:
                terms = json.loads(entry[0])
                if centre['features'].issuperset(terms):
                    parents.append((key, terms))
        choices = candidates(rows, centre, parents)
        # A generalist that already solves a problem has little residual
        # error. Its learned distinctions may still teach an inexperienced KEV.
        if not choices or n % 2 == 0:
            effects = [dict(r, residual=r['actual']) for r in rows]
            choices = candidates(effects, centre, parents) + choices
        for choice in choices:
            features = choice['features']
            key = self.pool.signature(head, action, features)
            if self.pool.lookup(key):
                continue
            dependencies = set(choice['parents'])
            dependencies.update(term[6:] for term in features if term.startswith('prior/'))
            anchor = min(features, key=lambda term: sum(term in r['features'] for r in rows))
            examples = lesson(rows, features)
            # Keep the lesson and the pre-learning baseline. The live model
            # starts empty and has to earn its own influence prospectively.
            matching = [r for r in rows if r['features'].issuperset(features)]
            origin = min(r['decision'] for r in matching)
            seed = sum(r['actual'] for r in matching) / len(matching)
            ident = self.pool.create(head, action, features, sorted(dependencies), anchor,
                                     examples=examples, start=origin, seed=seed)
            if ident is not None:
                return dict(id=ident, head=head, occurrences=choice['hits'],
                            parents=len(dependencies), inputs=len(features),
                            merit=choice['score'])
            break
        return None
