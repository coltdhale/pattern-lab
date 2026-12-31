"""Bounded planning over observed transitions and rewarded action sequences."""
from collections import Counter, deque
import json
import math

from .live_credit import SkillCredit
from .live_recall import StateRecall


class LiveWorld:
    def __init__(self, db, budget=32, discount=.9):
        self.db = db
        self.budget = budget
        self.discount = discount
        db.executescript("""
            CREATE TABLE IF NOT EXISTS live_moves (
                scope TEXT, state TEXT, action TEXT, visits INTEGER, rated INTEGER,
                value REAL, error REAL, progress REAL, mean REAL, advantage REAL, PRIMARY KEY(scope,state,action));
            CREATE TABLE IF NOT EXISTS live_edges (
                scope TEXT, state TEXT, action TEXT, successor TEXT, support REAL,
                PRIMARY KEY(scope,state,action,successor));
            CREATE INDEX IF NOT EXISTS live_edges_by_support ON live_edges(scope,state,action,support DESC);
            CREATE TABLE IF NOT EXISTS live_skills (
                id INTEGER PRIMARY KEY, scope TEXT, state TEXT, action TEXT,
                successor TEXT, child INTEGER, successes INTEGER, failures INTEGER,
                UNIQUE(scope,state,action,successor,child));
            CREATE TABLE IF NOT EXISTS live_alternatives (
                scope TEXT, state TEXT, action TEXT, estimate REAL, origin INTEGER,
                PRIMARY KEY(scope,state));
            CREATE TABLE IF NOT EXISTS live_reflection (
                decision_id INTEGER PRIMARY KEY, priority REAL);
            CREATE TABLE IF NOT EXISTS live_dream_quality (
                scope TEXT PRIMARY KEY, gain REAL, samples REAL, tick INTEGER);
            CREATE INDEX IF NOT EXISTS live_alternative_origin ON live_alternatives(origin);
            CREATE INDEX IF NOT EXISTS live_reflection_priority ON live_reflection(priority DESC);
        """)

        self.recall = StateRecall(db, budget)
        self.skill_credit = SkillCredit(db, budget, discount)

    def visit(self, scope, state, action):
        # Visits that end at a reset also count. They have no continuation.
        self.db.execute("""UPDATE live_edges SET support=.95*support
            WHERE scope=? AND state=? AND action=?""", (scope, state, action))
        self.db.execute("""INSERT INTO live_moves VALUES (?,?,?,1,0,0,0,0,0,0)
            ON CONFLICT(scope,state,action) DO UPDATE SET visits=visits+1""",
                        (scope, state, action))

    def link(self, previous, successor):
        key = previous['scope'], previous['state'], previous['action']
        self.db.execute("""INSERT INTO live_edges VALUES (?,?,?,?,1)
            ON CONFLICT(scope,state,action,successor) DO UPDATE SET support=support+1""",
                        (*key, successor))

    def rate(self, scope, state, action, reward, prediction):
        key = scope, state, action
        # Only the fast hypothesis needs replay. Order this bounded window
        # by decision so delayed ratings cannot masquerade as a recent change.
        # The newest rated decision owns the window, including when an
        # older reply arrives after the resource allocation has changed.
        latest = self.db.execute("""SELECT evidence FROM live_decisions
            WHERE scope=? AND state=? AND action=? AND reward IS NOT NULL
            ORDER BY id DESC LIMIT 1""", key).fetchone()
        budget = json.loads(latest[0]).get('resources', {}).get('planning', self.budget)
        rows = self.db.execute("""SELECT reward,evidence FROM live_decisions
            WHERE scope=? AND state=? AND action=? AND reward IS NOT NULL
            ORDER BY id DESC LIMIT ?""", (*key, budget)).fetchall()
        recent = advantage = progress = last_error = 0.
        for n, (target, data) in enumerate(reversed(rows), 1):
            prior = json.loads(data)['world']
            advantage = (.95 * advantage + (prior['mean'] - target)**2
                         - (prior['recent'] - target)**2)
            error = abs(target - prior['value'])
            if n > 1:
                progress = .8 * progress + .2 * (last_error - error)
            last_error = error
            rate = max(1 / n, abs(target - recent) / 2)
            recent += rate * (target - recent)
        self.db.execute("""UPDATE live_moves SET rated=rated+1,value=?,error=?,
            progress=?,mean=mean+(?-mean)/(rated+1),advantage=?
            WHERE scope=? AND state=? AND action=?""",
                        (recent, last_error, progress, reward, advantage, *key))
        error = abs(reward - prediction['value'])
        return error, prediction.get('prior_error', error) - error

    def skills(self, scope, state, budget=None):
        # Feedback arrival order determines the surrogate IDs. Break score
        # ties by the first actual episode, then by position in that episode.
        return self.db.execute("""SELECT id,action,successor,child,successes,failures
            FROM live_skills s WHERE scope=? AND state=?
            ORDER BY successes-failures DESC,
                (SELECT endpoint FROM live_skill_votes WHERE skill=s.id ORDER BY endpoint,start LIMIT 1),
                (SELECT start FROM live_skill_votes WHERE skill=s.id ORDER BY endpoint,start LIMIT 1),
                id LIMIT ?""", (scope, state, budget or self.budget)).fetchall()

    @staticmethod
    def utility(value, completion, compare_completion):
        # Switch units for the entire menu together. An unobserved outcome
        # carries neutral evidence even when its estimated payoff is large.
        return (completion or 0.) + .25 * math.tanh(value) if compare_completion else value

    def _terminal(self, scope, state, action, budget, total):
        # Give endings the same decay and denominator as successor edges.
        # Resets, missing feedback and edges outside the search stay neutral.
        rows = self.db.execute("""SELECT terminal,success,reward FROM live_decisions
            WHERE scope=? AND state=? AND action=? ORDER BY id DESC LIMIT ?""",
            (scope, state, action, budget))
        support = None
        for age, (terminal, success, reward) in enumerate(rows):
            if not terminal:
                continue
            sign = 2 * success - 1 if success is not None else (reward > 0) - (reward < 0)
            if sign:
                support = (support or 0.) + .95 ** age * sign
        return support / (1 + total) if support is not None else None

    def simulate(self, scope, state, actions, budget=None, work=None, *, capture=None):
        """Collect a local graph, then back up expected returns without recording visits."""
        budget = budget or self.budget
        frontier = deque([state])
        discovered = {state}
        graph = {}
        # A full root menu must leave room to consider its successors.
        remaining = budget + len(actions)
        while frontier and remaining:
            current = frontier.popleft()
            # Filter a donor's menu before limiting it. Otherwise popular
            # unavailable actions can crowd every requested option out.
            allowed = tuple(actions) if current == state else ()
            clause = ' AND action IN (' + ','.join('?' for _ in allowed) + ')' if allowed else ''
            rows = self.db.execute(f"""SELECT action,visits,rated,value,progress,mean,advantage,error FROM live_moves
                WHERE scope=? AND state=?{clause} ORDER BY visits DESC,action LIMIT ?""",
                                   (scope, current, *allowed, remaining)).fetchall()
            graph[current] = {}
            for action, visits, rated, recent, progress, mean, advantage, error in rows:
                if current == state and action not in actions:
                    continue
                remaining -= 1
                outcomes = self.db.execute("""SELECT successor,support FROM live_edges
                    WHERE scope=? AND state=? AND action=? ORDER BY support DESC,successor LIMIT ?""",
                                           (scope, current, action, budget)).fetchall()
                total = max(sum(weight for _, weight in outcomes), (1 - .95**visits) / .05)
                distribution = {next_state: weight / (1 + total) for next_state, weight in outcomes}
                graph[current][action] = dict(visits=visits, rated=rated, recent=recent, mean=mean,
                                              value=recent if advantage > 0 else mean,
                                              terminal=self._terminal(scope, current, action, budget, total),
                                              progress=progress, outcomes=distribution, error=error)
                for next_state in distribution:
                    if next_state not in discovered and len(discovered) < budget:
                        discovered.add(next_state)
                        frontier.append(next_state)

        # A rating is an immediate payoff. An intermediate cost can be
        # outweighed by a later success. Keep curiosity out of the return.
        returns, completions, objectives = {}, {}, {}
        cost = sum(1 + len(m['outcomes']) for moves in graph.values() for m in moves.values())
        for _ in range(budget):
            if work is not None:
                work[0] += cost
            updated, completed, goals = {}, {}, {}
            for origin, moves in graph.items():
                for action, move in moves.items():
                    future = sum(p * returns.get(dest, 0.) for dest, p in move['outcomes'].items())
                    move['future'] = self.discount * future
                    move['estimate'] = move['value'] + move['future']
                    # Movement costs are discounted. A later completion has
                    # the same sign regardless of how many moves led to it.
                    distribution = move['outcomes']
                    terminal = move['terminal']
                    move['route_completion'] = None
                    if terminal is not None or any(d in completions for d in distribution):
                        move['route_completion'] = ((terminal or 0.) +
                            sum(p * completions.get(d, 0.) for d, p in distribution.items()))
                    # Seek a reachable unresolved prediction. Recompute from
                    # actual error at each decision and taper with visits.
                    target = (move['error'] / math.sqrt(1 + move['visits']), origin, action)
                    for dest, p in move['outcomes'].items():
                        if dest in objectives:
                            score, goal, choice = objectives[dest]
                            target = max(target, (self.discount * p * score, goal, choice))
                    move['objective'] = target
                if moves:
                    comparable = any(m['route_completion'] is not None for m in moves.values())
                    best = max(moves.values(), key=lambda m: self.utility(
                        m['estimate'], m['route_completion'], comparable))
                    updated[origin] = best['estimate']
                    if comparable:
                        completed[origin] = best['route_completion'] or 0.
                    goals[origin] = max(m['objective'] for m in moves.values())
            if updated == returns and completed == completions and goals == objectives:
                break
            returns, completions, objectives = updated, completed, goals
        if capture is not None:
            capture.update(graph)
        return graph[state]

    def _transfer(self, scope, state, actions, matches, moves, budget, work):
        """Borrow a route only in the absence of direct local evidence."""
        missing = {a for a in actions if not (moves.get(a, {}).get('rated') or
                                               moves.get(a, {}).get('outcomes'))}
        if not missing:
            return {}
        # At most one additional simulation, irrespective of memory size.
        for donor, (strength, cues) in sorted(matches.items(), key=lambda item: -item[1][0]):
            known = self.db.execute("""SELECT action FROM live_moves WHERE scope=? AND state=?
                AND (rated>0 OR EXISTS(SELECT 1 FROM live_edges e WHERE e.scope=live_moves.scope
                  AND e.state=live_moves.state AND e.action=live_moves.action))""", (scope, donor))
            if not any(a in missing for (a,) in known):
                continue
            borrowed = self.simulate(scope, donor, missing, budget, work)
            differences = sorted(self.recall.cues(scope, state) ^ self.recall.cues(scope, donor))
            transfers = {}
            for action, prior in borrowed.items():
                if prior['rated'] or prior['outcomes']:
                    outcomes = prior['outcomes']
                    completion = self._completion(scope, donor, action, budget)
                    if completion is None:
                        completion = prior['route_completion']
                    transfers[action] = dict(
                        state=donor, strength=strength, cues=cues,
                        differences=differences, completion=completion,
                        objective=prior.get('objective'),
                        successor=max(outcomes, key=outcomes.get, default=None),
                        prediction=prior['value'] if prior['rated'] else None, future=prior['future'])
            return transfers
        return {}

    def _completion(self, scope, state, action, budget):
        rows = self.db.execute("""SELECT endpoint,outcome FROM live_returns
            WHERE scope=? AND state=? AND action=? ORDER BY decision DESC LIMIT ?""",
                               (scope, state, action, budget))
        votes = {endpoint: result for endpoint, result in rows if result}
        return sum(votes.values()) / len(votes) if votes else None

    @staticmethod
    def _probe(chosen, scores, behavior, rng):
        """An alternative must be plausible even when a habit warning fires."""
        if (not behavior or len(scores) < 2 or chosen != behavior['action']
                or behavior['pressure'] <= 0 or rng.random() >= behavior['pressure']):
            return chosen
        # The probe can abstain. Normalizing over alternatives alone forced
        # a switch even when every alternative had a predictable bad outcome.
        highest = scores[chosen]['score']
        others = [a for a in scores if a != chosen]
        weights = []
        for action in others:
            entry = scores[action]
            spread = entry['exploration']
            gap = (highest - entry['score']) / spread if spread > 0 else math.inf
            weights.append(entry['exploration_scale'] * math.exp(-.5 * gap * gap))
        behavior['probe_chance'] = max(weights)
        if rng.random() < behavior['probe_chance']:
            chosen = rng.choices(others, weights=weights, k=1)[0]
            behavior['probe'] = chosen
        return chosen

    @staticmethod
    def _repeat_cost(score, immediate, repeats):
        # Returning to the same state casts doubt on the predicted benefit
        # of this route. Preserve the immediate payoff and all real votes.
        return max(0., score - immediate) * repeats / (1 + repeats)

    def plan(self, scope, state, actions, credit, rng, continuation, matches=None,
             samples=None, behavior=None, *, budget=None, completions=None, outcomes=None, history=(), curiosity=None,
             direction=None, resources=None, inquiry=None, regulation=None, use_inquiry=False,
             intention=None, adviser=None, context=None, active=False, repeats_by_effect=None,
             recall_objectives=False, study_objectives=None, prospective=None, research=None,
             exposure=None, tip=None, forecast_only=False):
        budget = budget or self.budget
        work = [0]
        graph = {} if adviser else None
        moves = self.simulate(scope, state, actions, budget, work, capture=graph)
        transfers = self._transfer(scope, state, actions, matches or {}, moves, budget, work)
        alternative = None if forecast_only else self.db.execute("""SELECT a.action,a.origin,a.estimate,d.action FROM live_alternatives a
            JOIN live_decisions d ON d.id=a.origin
            WHERE a.scope=? AND a.state=? AND d.tick >=
            (SELECT tick FROM live_decisions ORDER BY id DESC LIMIT 1) - ?""",
            (scope, state, budget * budget)).fetchone()
        if alternative:
            gain, count = self.db.execute('SELECT gain,samples FROM live_dream_quality WHERE scope=?',
                                          (scope,)).fetchone() or (0., 0.)
            reflection_trust = (1 + gain / (1 + count)) / 2
        skills = {}
        sources = {state: 1.}
        sources.update({t['state']: t['strength'] for t in transfers.values()})
        for source, strength in (() if forecast_only else sources.items()):
            for ident, action, successor, child, hits, misses in self.skills(scope, source, budget):
                if source != state and action not in transfers:
                    continue
                if hits > misses and action in actions:
                    if action not in skills or ident == continuation:
                        skills[action] = (ident, successor, child, strength*(hits-misses)/(hits+misses+2))
        visits = sum(move['visits'] for move in moves.values())
        revisits = Counter(action for origin, action in history if origin == state)
        # Additional exploration is most useful when no reliable route is
        # available. Use real, local outcomes only. A route just tried in
        # this trajectory cannot suppress exploration after a return.
        evidence = (sum(results) / (1 + len(results))
                    for a, results in (outcomes or {}).items() if not revisits[a])
        reliable = max(0., max(evidence, default=0.))
        uncertainty = math.sqrt(1 - reliable * reliable)
        comparable = (any((outcomes or {}).values())
                      or any(f['support'] for f in (completions or {}).values())
                      or any(t['completion'] is not None for t in transfers.values())
                      or any(m['route_completion'] is not None for m in moves.values()))
        if alternative:
            reflected = self._reflection_values(scope, state, actions, moves, budget)
        scores = {}
        for action in actions:
            move = moves.get(action, {})
            seen = move.get('visits', 0)
            confidence = move.get('rated', 0)
            immediate = (confidence * move.get('value', 0.) + credit[action]) / (1 + confidence)
            if inquiry:
                recall_base = immediate
                recalled = (confidence * move.get('value', 0.) + inquiry[action]['recall']) / (1 + confidence)
                if use_inquiry:
                    immediate += regulation['weights']['recall'] * (recalled - immediate)
            future = move.get('future', 0.)
            transfer = transfers.get(action)
            if transfer:
                weight = transfer['strength'] / (1 + seen)
                if transfer['prediction'] is not None:
                    immediate += weight * (transfer['prediction'] - immediate)
                future = weight * transfer['future']
            # Blend the model rollout with actual discounted returns.
            # They describe the same payoff, so never add them together.
            rollout = immediate + future
            returns = (samples or {}).get(action, ())
            observed = sum(returns) / len(returns) if returns else None
            value = rollout
            if returns:
                weight = len(returns) / (1 + len(returns))
                value += .5 * weight * (observed - rollout)
            if inquiry:
                simple_return = value
                blind_return = immediate + inquiry[action].get('unconditional', inquiry[action]['future'])
                informed_return = immediate + inquiry[action]['future']
                investigation_weight = regulation['weights']['investigation']
                if inquiry[action].get('resolution_support', 0.):
                    # Interpolate between blind and answer-conditioned plans.
                    # Unsupported questions retain the ordinary estimator.
                    trust = inquiry[action]['resolution_support']
                    resolution = max(0., inquiry[action]['resolution'])
                    investigation_weight += trust * (resolution-investigation_weight)
                # Calibrate the value of answering over a matched elapsed
                # horizon. Sparse contexts borrow the immediate estimate.
                trust = inquiry[action].get('return_trust')
                if trust:
                    investigation_weight += trust['support']*(trust['weight']-investigation_weight)
                imagined_return = blind_return + investigation_weight * (informed_return - blind_return)
                if use_inquiry:
                    value += regulation['weights']['simulation'] * (imagined_return - value)
            # Estimate completion and efficiency separately. A long but
            # successful route keeps a positive completion vote.
            forecast = (completions or {}).get(action)
            support = forecast['support'] if forecast else 0.
            route = move.get('route_completion')
            # Shared features are a prior. Their support counts observations
            # across states, so it cannot drown out experience in this state.
            prior = forecast['value'] * support / (1 + support) if support else 0.
            likelihood = (prior + seen * route) / (1 + seen) if route is not None else prior
            if transfer and transfer['completion'] is not None:
                likelihood += transfer['strength'] * (transfer['completion'] - likelihood)
            finishes = (outcomes or {}).get(action, ())
            completion = (sum(finishes) + likelihood) / (1 + len(finishes))
            utility = self.utility(value, completion, comparable)
            if forecast_only:
                # Preserve predictions for learning and audit. No legacy
                # preference terms, random probes or routes in this path.
                row = scores[action] = dict(
                    recent=move.get('recent',0.), mean=move.get('mean',0.), immediate=immediate,
                    prior_error=move.get('error') if confidence else None, transfer=transfer,
                    value=value, rollout=rollout, planning_work=work[0]/(32*32),
                    completion=completion, completion_samples=len(finishes), compares_completion=comparable,
                    skill=None, dream=None, objective=None, score=0., exploration=0.,
                    progress=0., bonus=0., priority=0., repeat_cost=0.)
                if inquiry:
                    row.update(recall_base=recall_base, recalled=recalled, blind_return=blind_return,
                               simple_return=simple_return, informed_return=informed_return, imagined_return=imagined_return)
                continue
            # A consistent, observed terminal loss leaves little to discover.
            # Retain some uncertainty, including for an action last tried long ago.
            opportunity = uncertainty * (1 + min(0., move.get('terminal') or 0.))
            exploration = opportunity * math.sqrt(math.log(2 + visits)/(1 + seen))
            if curiosity:
                exploration += opportunity * curiosity[action]
            extra = 0.
            if behavior and action != behavior['action']:
                # Recover exploration even after a long history of visits.
                # Repeating an effective action creates zero pressure.
                extra = opportunity * behavior['pressure'] / math.sqrt(1 + behavior['exposure'].get(action, 0))
                exploration += extra
            if exposure is not None:
                visits_here, stalls = exposure
                pooled = visits_here[action]
                # Only attenuate undirected search. Preserve pressure against
                # habits and the value of reaching an informative opportunity.
                exploration = extra + (exploration-extra)/math.sqrt(1+max(0, pooled-seen))
                if tip and action == tip['first']:
                    exploration += opportunity*tip['bonus']/math.sqrt(1+stalls[action])
            progress = max(0., move.get('progress', 0.))
            skill = skills.get(action)
            # Skills and imagined alternatives can guide exploration until real evidence arrives.
            bonus = skill[3] / (1 + confidence) if skill else 0.
            if skill and skill[0] == continuation:
                bonus += skill[3] / (1 + seen)
            dream = None
            if alternative and alternative[0] == action:
                failed = alternative[3]
                current = reflected[failed]
                revised = reflected[action]
                advantage = min(alternative[2], revised) - current
                if advantage > 0:
                    incentive = reflection_trust * min(1., advantage) / math.sqrt(1 + seen)
                    bonus += incentive
                    dream = dict(origin=alternative[1], advantage=advantage, bonus=incentive)
            priority, goal, choice = move.get('objective', (0., None, None))
            # A recalled route can nominate the same unresolved prediction
            # the local graph would have pursued. Never stack the two scores.
            if (recall_objectives and transfer and transfer.get('objective')
                    and any(cue.startswith('prospect/') for cue in transfer['cues'])):
                error, target, control = transfer['objective']
                borrowed = error * transfer['strength'] / (1 + seen)
                if borrowed > priority:
                    priority, goal, choice = borrowed, target, control
            # The same exploration budget serves local and recalled questions.
            # A weaker or duplicate proposal never adds a second bonus.
            study = (study_objectives or {}).get(action)
            if study and study[0] > priority:
                priority, goal, choice = study
            objective = dict(state=goal, action=choice, priority=priority) if priority > 0 else None
            score = utility + exploration + progress + bonus + opportunity * priority
            repeats = revisits[action]
            repeat_cost = self._repeat_cost(score, immediate, repeats)
            if dream:
                # Credit only the part of the bonus that survives the discount.
                without = score - dream['bonus']
                dream['bonus'] -= repeat_cost - self._repeat_cost(without, immediate, repeats)
            scores[action] = dict(bonus=bonus, priority=opportunity*priority,
                                  score=score - repeat_cost, repeats=repeats, repeat_cost=repeat_cost,
                                  exploration_scale=opportunity,
                                  state_visits=visits,
                                  completion=completion, completion_samples=len(finishes),
                                  route_completion=route, compares_completion=comparable,
                                  abstract_prior=forecast['prior'] if forecast else 0.,
                                  utility=utility, planning_work=work[0] / (32 * 32), dream=dream,
                                  value=value, immediate=immediate, future=future,
                                  rollout=rollout, observed_return=observed,
                                  return_samples=len(returns), adaptive_exploration=extra,
                                  transfer=transfer, objective=objective,
                                  prior_error=move.get('error') if confidence else None,
                                  mean=move.get('mean', 0.), recent=move.get('recent', 0.),
                                  alternative_from=dream['origin'] if dream else None,
                                  exploration=exploration, progress=progress, skill=skill,
                                  outcomes=move.get('outcomes', {}))
            if inquiry:
                scores[action].update(recall_base=recall_base, recalled=recalled, blind_return=blind_return,
                                      simple_return=simple_return, informed_return=informed_return, imagined_return=imagined_return)
        if alternative:
            # A newer local feature or return can overturn a plausible graph
            # proposal even when the simulated comparison still favors it.
            suggestion = scores.get(alternative[0])
            original = scores.get(alternative[3])
            if suggestion and suggestion['dream'] and original and suggestion['utility'] <= original['utility']:
                suggestion['score'] -= suggestion['dream']['bonus']
                suggestion.update(dream=None, alternative_from=None)
        if forecast_only:
            if adviser:
                adviser.advise(context, scores, graph, state, budget, False, repeats_by_effect or {})
            if research:
                research.prepare(scores)
            return None, scores
        if direction is not None:
            direction.adjust(scores, scope, resources)
        if intention and intention['action'] in scores:
            candidate = scores[intention['action']]
            best_utility = max(row['utility'] for row in scores.values())
            if candidate['utility'] >= best_utility - .5:
                confidence = max(0., min(1., intention['confidence']))
                support = max(0, intention['support'])
                bonus = .25 * confidence * support / (1 + support)
                if intention['continued']:
                    bonus *= 1.5
                candidate['score'] += bonus
                candidate['intention_bonus'] = bonus
        if adviser:
            adviser.advise(context, scores, graph, state, budget, active, repeats_by_effect or {})
        if prospective:
            prospective.adjust(scores)
        if research:
            research.adjust(scores)
        highest = max(entry['score'] for entry in scores.values())
        chosen = rng.choice([action for action in actions if scores[action]['score'] == highest])
        chosen = self._probe(chosen, scores, behavior, rng)
        # Reward reflection only for a strict change in ranking. Agreement
        # with the original winner or a random probe cannot earn trust.
        proposal = scores[chosen]['dream']
        if proposal:
            other = max(scores[a]['score'] for a in actions if a != chosen)
            proposal['decisive'] = (not (behavior and behavior.get('probe')) and
                                    highest - proposal['bonus'] < other < highest)
        self.db.execute('DELETE FROM live_alternatives WHERE scope=? AND state=?', (scope, state))
        return chosen, scores

    def _reflection_values(self, scope, state, actions, moves, budget):
        results = {}
        for action in actions:
            result = self._completion(scope, state, action, budget)
            results[action] = (result if result is not None
                               else moves.get(action, {}).get('route_completion'))
        comparable = any(r is not None for r in results.values())
        return {a: self.utility(moves.get(a, {}).get('estimate', 0.), results[a], comparable)
                for a in actions}

    def dream(self):
        """Reconsider an observed failure using current transitions, without awarding credit."""
        with self.db:
            row = self.db.execute("""SELECT d.id,d.scope,d.state,d.action,d.options,d.evidence
                FROM live_reflection r JOIN live_decisions d ON d.id=r.decision_id
                ORDER BY r.priority DESC,r.decision_id LIMIT 1""").fetchone()
            if not row:
                return None
            ident, scope, state, failed, options, evidence = row
            self.db.execute('DELETE FROM live_reflection WHERE decision_id=?', (ident,))
            budget = json.loads(evidence).get('resources', {}).get('planning', self.budget)
            options = json.loads(options)
            others = [a for a in options if a != failed]
            if not others:
                return None
            estimates = self.simulate(scope, state, options, budget)
            values = self._reflection_values(scope, state, options, estimates, budget)
            # Break ties by evidence and a rotating offset. A menu's first
            # action should not win every unobserved counterfactual.
            start = ident % len(others)
            others = others[start:] + others[:start]
            alternative = max(others, key=lambda a: (
                values[a], -estimates.get(a, {}).get('visits', 0)))
            estimate = values[alternative]
            if estimate <= values[failed]:
                return None
            self.db.execute('INSERT OR REPLACE INTO live_alternatives VALUES (?,?,?,?,?)',
                            (scope, state, alternative, estimate, ident))
            return dict(decision_id=ident, hypothetical_action=alternative, estimated_value=estimate,
                        original_value=values[failed], advantage=estimate-values[failed],
                        uncertainty=1 / math.sqrt(1 + estimates.get(alternative, {}).get('visits', 0)))
