"""Induce conditional effects from confirmed, anonymous control transitions.

The bounded cases are evidence. A partition is a replaceable hypothesis
about which readings predict a difference in what a control can do.
"""
from collections import Counter
import math
from statistics import median

from .consequences import events
from .live_features import identity

WINDOW = 128
# The continuous readings, including light, both sides, flow, sound, the
# internal channels and the six colour samples. Exclude odometry and drift.
CHANNELS = (*range(2, 36), *range(39, 45))


def readings(sensors):
    return [sensors[i] for i in CHANNELS]


def outcomes(effect):
    return sorted({identity(e)[:16] for e in events(effect)})


def separation(cases, labels):
    """A bounded decision stump. Penalize small and unbalanced partitions.

    Require repeated examples on each side and a large change in the event
    rate. Conditional predictions are associations until prospectively tried.
    """
    n = len(cases)
    hits = sum(labels)
    if min(hits,n-hits) < 2:
        return None
    best, rule = 0., None
    for j, col in enumerate(zip(*(row['x'] for row in cases))):
        if max(col)-min(col) < 1e-5:
            continue
        ordered = sorted(zip(col, labels))
        left = 0
        for i in range(1,n):
            left += ordered[i-1][1]
            lo, hi = ordered[i-1][0], ordered[i][0]
            if i < 2 or n-i < 2 or hi-lo < 1e-5:
                continue
            a,b = left/i, (hits-left)/(n-i)
            if abs(a-b) < .5:
                continue
            quality = (a-b)**2*i*(n-i)/(hits*(n-hits))
            # Prefer a wide margin relative to the channel's observed range.
            if quality < .45:
                continue
            score = quality*(1+(hi-lo)/(ordered[-1][0]-ordered[0][0])*.01)
            if score > best:
                best = score
                rule = dict(channel=j, cut=(lo+hi)/2, high=b>a,
                            confidence=quality, margin=hi-lo)
    return rule


def enabled(rule, x):
    return (x[rule['channel']] >= rule['cut']) == rule['high']


def fit(cases):
    # Estimate joint motion from the same cases as each event. Numeric
    # changes are evidence even when there was no scored event.
    tokens = Counter(t for row in cases for t in row['effects'])
    rules = {}
    for token,_ in tokens.most_common(8):
        guard = separation(cases,[token in r['effects'] for r in cases])
        if guard:
            rules[token] = guard
    return rules


def leaf(rules, x):
    return tuple(t for t,r in sorted(rules.items()) if enabled(r,x))


def summary(cases):
    counts = Counter(t for r in cases for t in r['effects'])
    delta = [median(col) for col in zip(*(r['delta'] for r in cases))]
    return dict(n=len(cases), counts=dict(counts), delta=delta,
                reward=sum(r['reward'] for r in cases)/len(cases))


class Capabilities:
    def __init__(self, data):
        self.data = data
        self.cases = data.setdefault('cases', {})
        self.rules = data.setdefault('rules', {})
        self.cache = {}

    def observe(self, action, before, after, tokens, reward):
        rows = self.cases.setdefault(action, [])
        rows.append(dict(x=list(before), delta=[b-a for a,b in zip(before,after,strict=True)],
                         effects=list(tokens), reward=reward))
        del rows[:-WINDOW]
        self.rules[action] = fit(rows)
        self.cache.clear()

    def state(self, x):
        # Same available effects despite unrelated sensor or memory changes.
        # Keep opposite sides distinct even if both have some support.
        anchors = [(a,t,enabled(r,x)) for a,rules in sorted(self.rules.items())
                   for t,r in sorted(rules.items())]
        return identity(anchors)[:16] if anchors else None

    def predict(self, action, x):
        rows = self.cases.get(action)
        if not rows:
            return None
        rules = self.rules[action]
        path = leaf(rules,x)
        key = action,path
        if key not in self.cache:
            local = [row for row in rows if leaf(rules,row['x'])==path]
            # Unsupported intersections are unknown, never synthetic successes.
            self.cache[key] = summary(local) if local else None
        return self.cache[key]

    def interventions(self, menu, x):
        """Use supported changes relative to the other available controls."""
        models = {a:self.predict(a,x) for a in menu}
        viable = [r for r in models.values() if r and r['n']>=2]
        if len(viable)<2:
            return {}
        shared = [max(col)-min(col) < 1e-5 for col in zip(*(r['delta'] for r in viable))]
        return {a:[v if same else min(1.,max(0.,v+step))
                   for v,step,same in zip(x,r['delta'],shared,strict=True)]
                for a,r in models.items() if r and r['n']>=2}

    def inquiry(self, action, x):
        """Epistemic uncertainty of local effects, excluding irreducible noise."""
        local = self.predict(action,x)
        if not local:
            return 1.
        n = local['n']
        spread = max((abs(count/n-.5)*2 for count in local['counts'].values()),default=1.)
        return (1+spread)/(2*math.sqrt(n+1))
