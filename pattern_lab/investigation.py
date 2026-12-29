"""Read-only branching over the learned world. Predictions never act or train."""
from collections import Counter, defaultdict
import math

from .beliefs import UNKNOWN, normalize, uncertainty
from .live_features import identity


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
        self.queries = {}
        self.work = 0
        self.root = dict(situation['posterior'])
        # An unfamiliar state has no literal outgoing edges yet. Let it
        # query shared consequences while retaining an explicit unknown
        # alternative. These weights redistribute one prior, not extra votes.
        if situation.get('state') and self.root.get(UNKNOWN):
            current = str(situation['state'])
            mass = self.root[UNKNOWN] / 2
            self.root[UNKNOWN] -= mass
            self.root[current] = self.root.get(current, 0.) + mass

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
        durations = defaultdict(Counter)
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
                durations[label][target] += probability * weight * self.discount**intervals
        # Cap both visible answers and the hypotheses hidden behind each.
        # Fold omitted mass into uncertainty without renormalizing the wins.
        kept, discounts = {}, {}
        for i, (label, nodes) in enumerate(sorted(groups.items(), key=lambda p: -sum(p[1].values()))):
            retained = dict(nodes.most_common(self.width)) if i < self.width else {}
            unknown += max(0., sum(nodes.values()) - sum(retained.values()))
            if retained:
                kept[label] = retained
                discounts[label] = sum(durations[label][state] for state in retained)
        return kept, discounts, unknown

    def _question(self, action, groups, tables, blind, probabilities):
        """Find an observable distinction that could reverse a recommendation.

        A new observation rarely repeats every detail of a previous scene.
        A binary question about an actual detector can survive such changes.
        Score each possible answer on the same available controls.
        """
        if len(tables) < 2 or len(blind) < 2:
            return None
        presence = defaultdict(set)
        for label in tables:
            # Every hypothesis with this emission shares the same selected
            # firings. Do not use recalled associations as possible answers.
            state = next(iter(groups[label]))
            for cue in self.memory.signals(state):
                presence[cue].add(label)
        before = max(blind, key=blind.get)
        best = None
        partitions = set()
        for cue in sorted(presence, key=lambda k: (len(k), k)):
            positive = frozenset(presence[cue])
            if len(positive) == len(tables) or positive in partitions:
                continue
            partitions.add(positive)
            positive_mass = 0.
            gain = change = 0.
            answers = {}
            for name, labels in (('yes', positive), ('no', tables.keys() - positive)):
                mass = sum(probabilities[k] for k in sorted(labels))
                if name == 'yes':
                    positive_mass = mass
                row = {a: sum(probabilities[k] * tables[k][a] for k in sorted(labels)) / mass
                       for a in blind}
                advantage = max(row.values()) - row[before]
                if advantage > 1e-12:
                    change += mass
                    gain += mass * advantage
                answers[name] = row
            if gain > 0.:
                context = identity(['question',cue,sorted(blind)])
                key = (context,action)
                if key not in self.queries:
                    self.queries[key] = self.pool.inquiries.evidence(self.scope,context,action)
                n, share, benefit = self.queries[key]
                # Discount a cue that repeatedly failed to improve the
                # ordinary forecast. Keep an opportunity for new evidence.
                usefulness = (1+share)/(1+max(0.,-benefit))
                priority = gain*(usefulness + 1/math.sqrt(1+n))
                if best is None or priority > best['priority']:
                    best = dict(cue=cue, gain=gain, change=change, answers=answers,
                                positive=positive_mass, labels=positive, priority=priority,
                                context=context)
            if len(partitions) >= self.allocation['budget']['investigation']:
                break
        return best

    def _branch(self, belief, action, depth, *, ask=False):
        groups, discounts, unknown = self.paths(belief, action)
        diagnostic = dict(probabilities={UNKNOWN: unknown}, conditional={}, blind={},
                          information=0., changed=0., future=0., uncertainty=0., terminal=0.)
        if not groups:
            diagnostic['terminal'] = max(0., 1.-unknown)
            diagnostic['uncertainty'] = uncertainty(
                dict(unknown=unknown, terminal=diagnostic['terminal']))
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
                          for a in sorted(common)}
            # Preserve all common choices for a matched comparison. Only
            # the most promising receive the more expensive refinements.
            values = dict(candidates)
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
        diagnostic['uncertainty'] += uncertainty(dict(probabilities, terminal=diagnostic['terminal']))
        question = None
        tables = diagnostic['conditional']
        if tables:
            actions = set.intersection(*(set(v) for v in tables.values()))
            covered = sum(probabilities[k] for k in tables)
            if len(actions)>=2 and len(tables)>=2 and covered:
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
                if ask:
                    question = self._question(action, groups, tables, blind, probabilities)
                    if question:
                        diagnostic.update(question=question['cue'], context=question['context'],
                                          conditional=question['answers'], information=question['gain'],
                                          changed=question['change'], positive=question['positive'],
                                          covered=covered)
        # A constrained rollout that has to decide before the answer is
        # known. Evaluate the same available choices and durations.
        shared = set.intersection(*(set(t) for t in blind_values.values())) if blind_values else set()
        if shared:
            def best_return(labels):
                return max(sum(discounts[k]*blind_values[k][option] for k in sorted(labels))
                           for option in shared)
            diagnostic['unconditional'] = best_return(blind_values)
            if question:
                # A binary answer only reveals its partition. Letting it
                # select a different option per hidden state overstates value.
                yes = question['labels']
                diagnostic['future'] = best_return(yes)+best_return(blind_values.keys()-yes)
            elif ask:
                diagnostic['future'] = sum(best_return([label]) for label in blind_values)
        else:
            diagnostic['unconditional'] = diagnostic['future']
        return diagnostic

    def evaluate(self, options, base):
        q = self.root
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
            future = self._branch(q, action, self.allocation['horizon']-1, ask=True)
            context = future.get('context', self.situation['context'])
            control = self.pool.db.execute("""SELECT samples,gain,change FROM belief_inquiries
                WHERE scope=? AND context=? AND action=?""",
                (self.scope, context, action)).fetchone()
            trials, gain, change = control or (0,0.,0.)
            mass = (1 - .98**trials) / .02
            trust = self.pool.returns.trust(self.scope,context,action)
            predictions[action] = dict(future, return_trust=trust, recall=recall, support=support, disputed=disputed,
                                       work=1+allowance-self.work, previous_gain=gain/(1+mass),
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
            # Refine the existing search instead of replacing it with a
            # shallower one. The first pass's specialist calls are cached.
            self.work = allowance + values['work']-1
            branch = self._branch(self.root, action, self.allocation['horizon']-1, ask=True)
            consumed = max(1, allowance-self.work)
            spare -= consumed
            values.update(branch, work=values['work']+consumed)


def snapshot(situation, action, forecast, plan, allocation, *, decision=None, answer=None):
    # Retain only the chosen plan. Hypothetical branches are never inserted
    # into sensory, transition, episode or specialist training histories.
    issued = dict(state=situation['state'], scope_context=situation['context'],
                  context=forecast.get('context',situation['context']), probe=action,
                  informed_return=plan['informed_return'],
                  horizon=allocation['horizon'], disputed=forecast['disputed'],
                  disagreement=forecast['disagreement'],
                  unknown=situation['unknown'], entropy=situation['entropy'],
                  surprised=situation['surprised'], posterior=situation['posterior'],
                  prior=situation['prior'], information=forecast['information'],
                  changed=forecast['changed'], mass=forecast['probabilities'],
                  terminal=forecast['terminal'], work=forecast['work'],
                  recall_base=plan['recall_base'], recalled=plan['recalled'],
                  simple=plan['simple_return'], simulated=plan['imagined_return'],
                  blind_return=plan['blind_return'], question=forecast.get('question'),
                  positive=forecast.get('positive'))
    issued['decision'] = decision
    if forecast.get('question'):
        covered = forecast['covered']
        continuing = max(covered,sum(forecast['probabilities'].values()))
        # The unresolved fraction supplies no evidence for either answer.
        issued['positive'] = min(1.,(forecast['positive']+.5*(continuing-covered))/continuing)
    if answer is not None:
        issued['answer'] = answer
    # Avoid storing a recursive chain of entire prior decision trees.
    situation.pop('previous', None)
    # A next observation is only scored if the trajectory continues.
    situation['observation_probabilities'] = normalize(forecast['probabilities'])
    situation['pending_inquiry'] = dict(decision=decision, context=forecast.get('context', situation['context']),
                                       positive=issued['positive'],
                                       question=forecast.get('question'), action=action,
                                       conditional=forecast['conditional'], blind=forecast['blind'])
    return issued


def learn_answer(pool, scope, forecast, reward):
    answer = forecast.get('answer')
    if not answer:
        return
    if 'baseline' in answer and forecast.get('decision') is not None:
        pool.inquiries.learn(scope,forecast['decision'],answer,reward)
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
