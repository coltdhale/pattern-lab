"""Read-only branching over the learned world. Predictions never act or train."""
from collections import Counter, defaultdict
import math

from .beliefs import UNKNOWN, normalize, uncertainty


class Imagination:
    """One decision's scratch space, shared across competing first actions."""

    def __init__(self, pool, situation, scope, allocation, discount):
        self.pool = pool
        self.memory = pool.beliefs
        self.situation = situation
        self.scope = scope
        self.allocation = allocation
        self.discount = discount
        self.width = max(2, math.isqrt(allocation['budget']['investigation']))
        self.effects = {}
        self.estimates = {}
        self.forecasts = {}
        self.transitions = {}
        self.work = 0

    def values(self, state):
        if state not in self.estimates:
            self.estimates[state] = self.memory.values(state)
        return self.estimates[state]

    def features(self, state):
        if state not in self.effects:
            self.effects[state] = self.memory.features(state)
        return self.effects[state]

    def conditional(self, state, action):
        """Let a predicted observation activate other learned models."""
        key = (state, action)
        if key not in self.forecasts:
            terms, _, _ = self.features(state)
            baseline = self.values(state).get(action, 0.)
            trace = self.pool.advise(dict(terms=terms, budget=self.width**2, observer={}),
                                     self.scope, 'immediate', action, baseline, imagined=True)
            self.forecasts[key] = trace['value']
        return self.forecasts[key]

    def paths(self, belief, action):
        # Condition separately on each possible answer. Preserve alternatives
        # that would have produced identical observations.
        groups = defaultdict(Counter)
        discounts = Counter()
        unknown = belief.get(UNKNOWN, 0.)
        for state, probability in belief.items():
            if state == UNKNOWN:
                continue
            key = (state, action)
            if key not in self.transitions:
                self.transitions[key] = self.memory.transition(state, action, self.width)
            edges, missing = self.transitions[key]
            unknown += probability * missing
            for target, weight, seconds in edges:
                _, _, label = self.features(target)
                if label is None:
                    unknown += probability * weight
                    continue
                expected = self.situation['duration']
                intervals = max(1., seconds / expected) if expected and seconds is not None else 1.
                groups[label][target] += probability * weight
                discounts[label] += probability * weight * self.discount**intervals
        return groups, discounts, unknown

    def _branch(self, belief, action, depth):
        groups, discounts, unknown = self.paths(belief, action)
        diagnostic = dict(probabilities={UNKNOWN: unknown}, conditional={}, blind={},
                          information=0., changed=0., future=0., uncertainty=0., terminal=0.)
        if not groups:
            diagnostic['terminal'] = max(0., 1.-unknown)
            return diagnostic
        blind_values = {}
        for label, successors in sorted(groups.items(), key=lambda p: -sum(p[1].values())):
            p = sum(successors.values())
            diagnostic['probabilities'][label] = p
            posterior = normalize(successors)
            diagnostic['uncertainty'] += p * uncertainty(posterior)
            # Only generalize across controls available under all explanations.
            menus = [set(self.features(k)[1]) for k in posterior]
            common = set.intersection(*menus) if menus else set()
            if not common:
                continue
            candidates = {a:sum(weight * self.values(z).get(a, 0.) for z,weight in posterior.items())
                          for a in common}
            values = {}
            for option in sorted(common, key=lambda a: (-candidates[a], a))[:self.width]:
                estimate = candidates[option]
                if self.work > 0:
                    self.work -= 1
                    estimate = sum(weight * self.conditional(z, option) for z,weight in posterior.items())
                values[option] = estimate
                if depth > 1 and self.work > 0:
                    self.work -= 1
                    values[option] += self._branch(posterior, option, depth-1)['future']
            blind_values[label] = values
            diagnostic['conditional'][label] = candidates
            diagnostic['future'] += discounts[label] * max(values.values())

        # The free-observation comparison uses the same controls on both
        # sides. Never add this value as a bonus to the costed rollout.
        probabilities = diagnostic['probabilities']
        diagnostic['terminal'] = max(0., 1. - sum(probabilities.values()))
        tables = diagnostic['conditional']
        if tables:
            actions = set.intersection(*(set(v) for v in tables.values()))
            covered = sum(probabilities[k] for k in tables)
            if actions and covered:
                blind = {a:sum(probabilities[k] * row[a] for k,row in tables.items())/covered
                         for a in sorted(actions)}
                diagnostic['blind'] = blind
                best = max(blind, key=blind.get)
                for label, row in tables.items():
                    best_after = max(row[a] for a in actions)
                    p = probabilities[label]
                    diagnostic['information'] += p * max(0., best_after-row[best])
                    if best_after > row[best]:
                        diagnostic['changed'] += p
        # A constrained rollout that has to decide before the answer is
        # known. Evaluate the same available choices and durations.
        shared = set.intersection(*(set(t) for t in blind_values.values())) if blind_values else set()
        diagnostic['unconditional'] = (max(
            sum(discounts[k] * table[option] for k,table in blind_values.items()) for option in shared)
            if shared else diagnostic['future'])
        return diagnostic

    def evaluate(self, options, base):
        q = self.situation['posterior']
        budget = self.allocation['budget']
        known = {z:self.values(z) for z in q if z != UNKNOWN}
        common = set(options)
        preferred = {max(common, key=lambda a: (row.get(a, 0.), a))
                     for row in known.values() if len(common.intersection(row)) > 1}
        disputed = len(preferred) > 1
        predictions = {}
        for action in options:
            support = sum(q[z] for z, row in known.items() if action in row)
            recall = ((1-support) * base[action] +
                      sum(q[z] * row[action] for z,row in known.items() if action in row))
            self.work = max(1, budget['simulation']//len(options))
            allowance = self.work
            future = self._branch(q, action, self.allocation['horizon']-1)
            control = self.pool.db.execute("""SELECT samples,gain,change FROM belief_inquiries
                WHERE scope=? AND context=? AND action=?""",
                (self.scope, self.situation['context'], action)).fetchone()
            trials, gain, change = control or (0,0.,0.)
            predictions[action] = dict(future, recall=recall, support=support, disputed=disputed,
                                       work=1+allowance-self.work, previous_gain=gain/(1+trials),
                                       observed_changes=change, attempts=trials)
        return predictions

    def arbitrate(self, estimates, forecasts):
        """Spend a second pass where alternative predictions disagree most."""
        opportunities = {}
        for action, values in estimates.items():
            trace = forecasts[action]
            spread = max(trace[head]['disagreement'] for head in ('immediate','completion'))
            values['disagreement'] = spread
            values['disputed'] = values['disputed'] or spread > 0
            opportunity = (values['information'] + max(0.,values['previous_gain']) +
                           spread * (values['changed'] + 1 / math.sqrt(1+values['attempts'])))
            opportunities[action] = opportunity / max(1, values['work'])
            if 'resolution' in values:
                opportunities[action] *= 1 + values['resolution']
        spare = self.allocation['budget']['investigation']
        for action in sorted(opportunities, key=opportunities.get, reverse=True):
            if spare <= 0 or opportunities[action] <= 0:
                break
            values = estimates[action]
            # Extra search changes only the predicted future. It never
            # increases a world's reward for asking a question.
            allowance = min(spare, max(1, self.allocation['horizon']))
            self.work = allowance
            branch = self._branch(self.situation['posterior'], action, self.allocation['horizon'])
            consumed = max(1, allowance-self.work)
            spare -= consumed
            values.update(branch, work=values['work']+consumed)


def snapshot(situation, action, forecast, plan, allocation):
    # Retain only the chosen plan. Hypothetical branches are never inserted
    # into sensory, transition, episode or specialist training histories.
    issued = dict(state=situation['state'], scope_context=situation['context'],
                  horizon=allocation['horizon'], disputed=forecast['disputed'],
                  disagreement=forecast['disagreement'],
                  unknown=situation['unknown'], entropy=situation['entropy'],
                  surprised=situation['surprised'], posterior=situation['posterior'],
                  prior=situation['prior'], information=forecast['information'],
                  changed=forecast['changed'], mass=forecast['probabilities'],
                  terminal=forecast['terminal'], work=forecast['work'],
                  recall_base=plan['recall_base'], recalled=plan['recalled'],
                  simple=plan['simple_return'], simulated=plan['imagined_return'],
                  blind_return=plan['blind_return'])
    old = situation.get('previous')
    if old and action in old['blind']:
        observed = old['conditional'].get(situation['observation'], {})
        if action in observed:
            issued['answer'] = dict(context=old['context'], question=old['action'],
                                    trace=old.get('trace'),
                                    blind=old['blind'][action], informed=observed[action],
                                    changed=max(observed, key=observed.get) != max(old['blind'], key=old['blind'].get))
    # Avoid storing a recursive chain of entire prior decision trees.
    situation.pop('previous', None)
    situation['observation_probabilities'] = forecast['probabilities']
    situation['pending_inquiry'] = dict(context=situation['context'], action=action,
                                       conditional=forecast['conditional'], blind=forecast['blind'])
    return issued


def learn_answer(pool, scope, forecast, reward):
    answer = forecast.get('answer')
    if not answer:
        return
    predicted = answer['informed']
    ordinary = answer['blind']
    gain = (ordinary-reward)**2 - (predicted-reward)**2
    if answer.get('trace'):
        # The two compared reward predictions lie in [-1,1]. Dividing
        # squared-loss improvement by four preserves sign and bounds.
        pool.settle(answer['trace'], scope, 'inquiry', answer['question'], gain/4)
    pool.db.execute("""INSERT INTO belief_inquiries VALUES (?,?,?,1,?,?)
        ON CONFLICT(scope,context,action) DO UPDATE SET samples=samples+1,
        gain=.98*gain+excluded.gain,change=change+excluded.change""",
                    (scope, answer['context'], answer['question'], gain, int(answer['changed'])))
    pool.effort.learn(scope, 'investigation', ordinary, predicted, reward, 1.)
