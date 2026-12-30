"""Learn conditions for a previously observed operation from sensory transitions.

No world imports, action vocabulary, evaluator labels or reward. A prerequisite
is considered only for an operation that an existing plan already requires.
The index is a disposable projection of the confined learner's episodic log.
"""
from collections import defaultdict, deque
from dataclasses import dataclass
import math


@dataclass(slots=True)
class Step:
    source: int
    target: int
    action: str
    before: tuple
    after: tuple
    fields: dict
    result: dict
    menu: frozenset
    following: frozenset

    @property
    def site(self):
        return self.before[:2]


@dataclass(frozen=True)
class Contrast:
    test: tuple
    likely: float
    unlikely: float
    support: int
    checked: int
    gain: float


def present(test, values, fields, menu):
    kind, key, *args = test
    if kind == 'available':
        return key in menu
    value, positive = args
    if kind == 'field':
        return (fields[key] == value) == positive if key in fields else None
    return (values[key] >= value) == positive if key < len(values) else None


def _check(source):
    # Keep the same observation in the same fold when a window slides.
    return source * 2654435761 % 2**32 < 2**30


def _likelihood(hits, n, p):
    return hits*math.log(p) + (n-hits)*math.log1p(-p)


def _tally(totals, bins, ident, entries, hit, numeric):
    # Training count, training hits, check count, check hits. A record
    # keeps its fold as the recent window advances and after restoration.
    offset = 2 if _check(ident) else 0
    for key, value in entries:
        bucket = min(15, int(value * 16)) if numeric else value
        for row in (totals.setdefault(key, [0]*4), bins[key].setdefault(bucket, [0]*4)):
            row[offset] += 1
            row[offset+1] += int(hit)


def _fit(samples, numeric, counts=None):
    """Fit one split, then compare it to a constant on separate observations.

    Mark omissions are unknown. Channels appended in a later lifetime are
    tested only on episodes where they were actually present. A held-out
    result can veto the training winner but cannot select a replacement.
    """
    if counts is None:
        totals, bins = {}, defaultdict(dict)
        for step, hit in samples:
            entries = enumerate(step.before) if numeric else step.fields.items()
            _tally(totals, bins, step.source, entries, hit, numeric)
    else:
        totals, bins = counts
    best = None
    for key, groups in bins.items():
        total = totals[key]
        if len(groups) < 2 or total[0] < 8:
            continue
        portion = [0]*4
        for point, counts in sorted(groups.items(), reverse=True):
            portion = [x+y for x,y in zip(portion, counts)] if numeric else counts
            rest = [x-y for x,y in zip(total, portion)]
            if min(portion[0], rest[0]) < 3:
                continue
            yes, no = (g[1]/g[0] for g in (portion, rest))
            # Compare explained variation on the same eligible samples.
            # A newly added channel must not lose just for being younger.
            variance = total[1]*(total[0]-total[1])
            improvement = (yes-no)**2 * portion[0]*rest[0]/(variance+1)
            if best is None or improvement > best[0]:
                test = ('sensor' if numeric else 'field', key,
                        point/16 if numeric else point, yes > no)
                best = improvement, test, total, (portion, rest) if yes > no else (rest, portion)
    if not best or not best[0]:
        return None
    _, test, total, groups = best
    if min(g[2] for g in groups) < 1 or not 0 < total[3] < total[2]:
        return None
    base = (total[1]+1)/(total[0]+2)
    evidence = -_likelihood(total[3], total[2], total[3]/total[2])
    gain = 0.
    rates = []
    for n, hits, checks, positives in groups:
        forecast = (hits+1)/(n+2)
        evidence += _likelihood(positives, checks, forecast)
        gain += positives*((1-base)**2-(1-forecast)**2)
        gain += (checks-positives)*(base**2-forecast**2)
        rates.append(forecast)
    # A positive score alone readily admits chance splits. Compare with
    # even the best constant fit on the check set before allowing influence.
    if evidence < math.log(12) or gain <= 0 or rates[0] <= rates[1]:
        return None
    return Contrast(test, *rates, total[0]+total[2], total[2], gain/total[2])


def contrast(samples, *, numeric, counts=None):
    """Shorter memories must improve predictions on matched recent readings."""
    samples = list(samples)
    current = _fit(samples, numeric, counts)
    windows = [samples] if counts is not None else []
    windows.extend(samples[-width:] for width in (256, 64) if len(samples) > width)
    for recent in windows:
        challenger = _fit(recent, numeric)
        if current is None:
            current = challenger
            continue
        if challenger and current.test == challenger.test:
            continue
        prior = revised = checks = hits = 0
        for s, outcome in recent:
            if not _check(s.source):
                continue
            old = present(current.test, s.before, s.fields, s.menu)
            new = present(challenger.test, s.before, s.fields, s.menu) if challenger else None
            if old is None or (challenger and new is None):
                continue
            prior += _likelihood(outcome, 1, current.likely if old else current.unlikely)
            if challenger:
                revised += _likelihood(outcome, 1, challenger.likely if new else challenger.unlikely)
            checks += 1
            hits += int(outcome)
        if not challenger:
            # A vanished relationship need not have a replacement.
            revised = _likelihood(hits, checks, (hits+1)/(checks+2))
        if checks >= 8 and revised-prior > math.log(12):
            current = challenger
    return current


@dataclass(frozen=True)
class Precursor:
    action: str
    probability: float
    qualifier: Contrast | None
    evidence: int


class Sensorimotor:
    """Bounded, rebuildable index for the physical stream only."""
    capacity = 16384

    def __init__(self, history=None):
        self.steps = deque(maxlen=self.capacity)
        self.history = history
        self.counts = {}
        self.by_site = {}
        self.models = {}
        self.revision = 0

    def record(self, step):
        if len(self.steps) == self.capacity:
            expired = self.steps[0]
            if self.by_site.get(expired.site) is expired:
                del self.by_site[expired.site]
        self.steps.append(step)
        for (action, src, dest), counts in self.counts.items():
            if action == step.action:
                self._observe(counts, src, dest, step.source, step.before, step.fields, step.result)
        self.by_site[step.site] = step
        self.revision += 1
        # Each fit is shared by several planning calls. Actual readings,
        # fields and allowed controls are always checked again.
        if self.revision % 32 == 0 or self.revision < 64:
            self.models.clear()
        if len(self.by_site) > 256:
            self.by_site.pop(next(iter(self.by_site)))

    @staticmethod
    def _observe(counts, source, destination, ident, readings, before, after):
        if source in before and destination in after and before.get(destination) != before[source]:
            _tally(*counts, ident, enumerate(readings), after[destination] == before[source], True)

    def transfer(self, action, source, destination):
        key = action, source, destination
        if key not in self.models:
            samples = [(s, s.result[destination] == s.fields[source]) for s in self.steps
                       if s.action == action and source in s.fields and destination in s.result
                       and s.fields.get(destination) != s.fields[source]]
            model = contrast(samples, numeric=True)
            if model is None and self.history is not None:
                # An absence of opportunities is not disproof. Rebuild an
                # exact histogram on demand from original receipts, counting
                # each once. Do not add the recent window to that histogram.
                if key not in self.counts:
                    counts = {}, defaultdict(dict)
                    for ident, readings, before, after in self.history(action):
                        self._observe(counts, source, destination, ident, readings, before, after)
                    if len(self.counts) >= 32:
                        self.counts.pop(next(iter(self.counts)))
                    self.counts[key] = counts
                model = contrast(samples, numeric=True, counts=self.counts[key])
            self.models[key] = model
        return self.models[key]

    def assess(self, item, marks, route, split, operation, path):
        """Compare the predicted transition now with a supported detour."""
        values = tuple(item['sensors'])
        frame = values, marks, item['actions']
        match = present(split.test, *frame)
        if match is None:
            return
        _, channel, cutoff, high = split.test
        prediction = split.likely if match else split.unlikely
        previous = self.steps[-1].after if self.steps and not item.get('reset_context') else ()
        advancing = channel < len(previous) and (values[channel]-previous[channel])*(1 if high else -1) > 0
        report = dict(channel=channel, cutoff=cutoff, high=high, matched=match,
                      trials=split.support, checked=split.checked, gain=split.gain,
                      advancing=advancing, operation=operation, chance=prediction, alternative=None)
        route['sensation'] = report
        terminal_value = route['value']
        route['value'] = terminal_value * prediction
        # The comparison below is about initiating a change. It has no
        # evidence about restarting a change already in progress.
        if match or advancing:
            return
        plan = self.alternative(frame, split.test, path)
        if plan:
            chance, actions, effects, evidence, site = plan
            # The goal still requires the original operation later. Use
            # the learned probability of that step under the other reading.
            projected = chance * split.likely
            if projected > prediction:
                report['alternative'] = actions[0]
                route['value'] = terminal_value * projected
                route.update(actions=actions, effects=effects, stage='investigate',
                             condition=effects[-1], evidence=evidence, destination=site)

    def question(self, item, marks, operation, source, destination, path):
        """Could the same operation behave differently in a neglected context?

        Either side of a validated split can be the less explored one. A
        suggestion shares the existing exploration budget. It has no reward
        and no authority to issue the proposed control.
        """
        if item.get('goal') or item.get('reset_context'):
            return
        split = self.transfer(operation, source, destination)
        if not split:
            return
        _, i, cutoff, _ = split.test
        values = tuple(item['sensors'])
        if i >= len(values):
            return
        key = ('coverage', operation, source, destination, i, cutoff)
        if key not in self.models:
            low = high = 0
            for step in reversed(self.steps):
                if (step.action != operation or i >= len(step.before)
                        or source not in step.fields or destination not in step.result
                        or step.fields[source] == step.fields.get(destination)):
                    continue
                if step.before[i] >= cutoff:
                    high += 1
                else:
                    low += 1
                if high + low >= 256:
                    break
            self.models[key] = low, high
        low, high = self.models[key]
        if low + high < 16 or low == high:
            return
        target = ('sensor', i, cutoff, high < low)
        frame = values, marks, item['actions']
        if present(target, *frame):
            if operation not in item['actions'] or source not in marks or marks.get(destination) == marks[source]:
                return
            probability, controls = 1., [operation]
        else:
            previous = self.steps[-1].after
            sign = 1 if high < low else -1
            if i < len(previous) and (values[i]-previous[i])*sign > 0:
                return
            plan = self.alternative(frame, target, path)
            if not plan:
                return
            probability, controls = plan[:2]
        if not controls or controls[0] not in item['actions']:
            return
        disparity = abs(high-low)/(2+high+low)
        gain = (split.likely - split.unlikely) * disparity * math.sqrt(probability)
        if gain > 0:
            return dict(first=controls[0], option=operation, hops=len(controls),
                        trials=min(low, high), bonus=gain,
                        experiment=dict(channel=i, cutoff=cutoff, high=high < low,
                                        compared=high+low, checked=split.checked))

    def precursors(self, test):
        """Which choices preceded an onset more often than the background?

        A rising signal does not give every subsequent control an independent
        success. For a local field or menu, motion can reveal another place
        but cannot demonstrate a change to the original place.
        """
        if test in self.models:
            return self.models[test]
        examples = defaultdict(list)
        successes = defaultdict(list)
        prior = None
        for step in self.steps:
            previous = prior
            prior = step
            if present(test, step.before, step.fields, step.menu) is not False:
                continue
            if test[0] == 'sensor':
                _, i, _, positive = test
                sign = 1 if positive else -1
                if i >= len(step.after) or not previous or previous.target != step.source:
                    continue
                if i >= len(previous.before) or sign*(step.before[i]-previous.before[i]) > 0:
                    continue
                changed = sign*(step.after[i]-step.before[i]) > 0
            else:
                if step.site != step.after[:2]:
                    continue
                changed = present(test, step.after, step.result, step.following)
                if changed is None:
                    continue
            examples[step.action].append((step, changed))
            if changed:
                successes[step.action].append(step.source)
        total = sum(map(len, examples.values()))
        hits = sum(map(len, successes.values()))
        ranked = []
        for action, ids in successes.items():
            samples = examples[action]
            n = len(samples)
            if len(ids) < 3 or total == n:
                continue
            background = (1+hits-len(ids))/(2+total-n)
            rate = len(ids)/(n+2)
            if rate <= background:
                continue
            # Discount small, noisy differences from the other controls.
            margin = rate-background-2*math.sqrt(rate*(1-rate)/n + background*(1-background)/(total-n))
            if margin > 0:
                ranked.append((margin, action, rate, ids[-1]))
        result = []
        for _, action, rate, witness in sorted(ranked, reverse=True)[:3]:
            condition = contrast(examples[action], numeric=False)
            result.append(Precursor(action, rate, condition, witness))
        self.models[test] = result
        return result

    def alternative(self, item, test, path, depth=4, visited=()):
        """Search backwards to a reachable, supported first experiment."""
        if not depth or test in visited:
            return None
        values, marks, menu = item
        here = values[:2]
        ranked = []
        for cause in self.precursors(test):
            action, condition = cause.action, cause.qualifier
            wanted = condition.test if condition else None
            matches = present(wanted, *item) if wanted else True
            chance = condition.likely if condition else cause.probability
            if action in menu and matches:
                expected = list(test)
                if test[0] == 'sensor':
                    expected = ['direction', test[1], values[test[1]], test[3]]
                ranked.append((chance, [action], [expected], cause.evidence, here))
                continue
            # Prefer a remembered place with the missing opportunity. A route
            # ends at the next verifiable location, never at an imagined fact.
            for site, step in self.by_site.items():
                if site == here or action not in step.menu:
                    continue
                # Search for the first step of the chain even if a later
                # field has never been visible from the current location.
                confirmed = not wanted or present(wanted, step.before, step.fields, step.menu)
                if not confirmed and matches is not None:
                    continue
                route = path(site)
                if route:
                    controls, support, effects = route
                    p = chance if confirmed else cause.probability
                    ranked.append((p*support*.9**len(controls), controls, effects, step.source, site))
            needed = ('available', action) if action not in menu else wanted
            if needed:
                plan = self.alternative(item, needed, path, depth-1, visited+(test,))
                if plan:
                    probability, controls, effects, witness, site = plan
                    ranked.append((chance*.9*probability, controls, effects, witness, site))
        return max(ranked, key=lambda p:p[0], default=None)
