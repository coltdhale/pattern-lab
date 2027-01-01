"""Prospective decisions and delayed, once-only credit for live behavior."""
import json
import random

from .live_credit import add_clock, credit
from .live_context import Episodes
from .live_intentions import Intentions, anchor
from .live_features import identity
from .live_world import LiveWorld
from .purpose import purpose
from .offers import OfferLearner, decode
from .prerequisites import apply_forecast
from .sequence_rules import Prediction
from .investigation import Imagination, snapshot, learn_answer


class LiveDecisions:
    def __init__(self, db, pathways, sequences=None):
        self.db = db
        self.pathways = pathways
        self.sequences = sequences
        self.world = LiveWorld(db)
        self.intentions = Intentions(db, self.world.discount)
        self.exploration = {}
        self.rng = random.Random(0)
        self.offers = OfferLearner(db)
        db.executescript("""
            CREATE TABLE IF NOT EXISTS live_decisions (
                id INTEGER PRIMARY KEY, stream TEXT, scope TEXT, state TEXT,
                action TEXT, options TEXT, parent INTEGER, evidence TEXT,
                skill INTEGER, feedback_id INTEGER, reward REAL, terminal INTEGER);
            CREATE INDEX IF NOT EXISTS live_parent ON live_decisions(parent);
            CREATE INDEX IF NOT EXISTS live_rated_steps ON live_decisions(scope,state,action,id DESC)
                WHERE reward IS NOT NULL;
            CREATE TABLE IF NOT EXISTS live_role_credit (
                scope TEXT, relation TEXT, slot INTEGER, total REAL, weight REAL,
                gain REAL, PRIMARY KEY(scope,relation,slot));
            CREATE TABLE IF NOT EXISTS live_credit (
                scope TEXT, action TEXT, feature TEXT, value REAL, weight REAL,
                gain REAL, PRIMARY KEY(scope,action,feature));
            CREATE TABLE IF NOT EXISTS live_intentions (
                stream TEXT, scope TEXT, target TEXT, action TEXT,
                followed INTEGER, decision INTEGER,
                PRIMARY KEY(stream,scope));
        """)

        if not any(row[1] == 'terminal' for row in db.execute('PRAGMA table_info(live_decisions)')):
            db.execute('ALTER TABLE live_decisions ADD COLUMN terminal INTEGER')
        if not any(row[1] == 'success' for row in db.execute('PRAGMA table_info(live_decisions)')):
            db.execute('ALTER TABLE live_decisions ADD COLUMN success INTEGER')
        for table in ('live_decisions', 'live_role_credit', 'live_credit', 'pathway_returns'):
            add_clock(db, table)
        self.episodes = Episodes(db, pathways, self.world)

    def estimate(self, scope, action, nodes):
        """A local specialist must improve on its parent on future rated decisions."""
        keys = list(dict.fromkeys(nodes))
        marks = ','.join('?' for _ in range(len(keys)+1))
        records = self.db.execute(f"""SELECT feature,value,weight,gain FROM live_credit
            WHERE scope=? AND action=? AND feature IN ({marks})""", (scope, action, '', *keys))
        stats = {name: (value, weight, gain) for name, value, weight, gain in records}
        total, support, _ = stats.get('', (0., 0., 0.))
        base = total / (1 + support)
        forecasts = {}
        numerator, denominator = base, 1.
        for node in keys:
            total, weight, gain = stats.get(node, (0., 0., 0.))
            forecasts[node] = (base + total) / (1 + weight)
            if gain > 0:
                numerator += gain * forecasts[node]
                denominator += gain
        return dict(base=base, estimates=forecasts, value=numerator/denominator,
                    support=support)

    def bind(self, scope, options, estimates, firings):
        """Compare selecting a bound variable with choosing its literal name."""
        # A sliding signature may bind to several tokens. Only an unambiguous
        # variable can recommend an action, and it receives at most one vote.
        tokens = {}
        for firing in firings:
            if not firing.name.startswith('roles/'):
                continue
            for slot, token in enumerate(firing.inputs):
                tokens.setdefault((firing.name, slot), set()).add(token)
        for (relation, slot), bindings in tokens.items():
            if len(bindings) != 1:
                continue
            token = next(iter(bindings))
            if token not in options:
                continue
            row = self.db.execute("""SELECT total,weight,gain FROM live_role_credit
                WHERE scope=? AND relation=? AND slot=?""", (scope, relation, slot)).fetchone()
            total, weight, gain = row or (0., 0., 0.)
            entry = estimates[token]
            literal = entry.setdefault('literal', entry['value'])
            bound = (total + literal) / (1 + weight)
            entry.setdefault('bindings', []).append((relation, slot, bound))
            if gain > entry.get('binding_gain', 0.):
                entry.update(value=bound, binding_gain=gain, selected_role=(relation, slot))

    def learn_roles(self, scope, trace, reward, tick):
        for relation, slot, predicted in trace.get('bindings', ()):
            gain = (trace['literal'] - reward)**2 - (predicted - reward)**2
            credit(self.db, 'live_role_credit', dict(scope=scope, relation=relation, slot=slot),
                   dict(total=reward, weight=1, gain=gain), tick)

    def next_tick(self):
        last = self.db.execute('SELECT tick FROM live_decisions ORDER BY id DESC LIMIT 1').fetchone()
        return (last[0] if last else 0) + 1

    def choose(self, item, working, candidates, threshold, margin, last_sent, cooldown, now):
        options = item.get('actions') or []
        explorer = self.exploration.get(item['stream'])
        body = getattr(explorer,'body',None)
        centralized = bool(body and body.active)
        capability = body.state if centralized else None
        offers = decode(item) if self.offers.mode != 'off' else None
        domain = 'actions' if options else working['domain']
        scope = json.dumps([item.get('goal'), domain])
        scene = [item.get(k) for k in ('image', 'text', 'symbols', 'sensors')] + [sorted(options)]
        if item.get('timing'):
            scene.append(item['timing']['band'])
        visible = identity(scene)
        memory = working['memory']
        resources = working['resources']
        budget = resources['planning']
        depth = working['depth']
        history = []
        menu = identity(sorted(options))
        state = identity([visible, memory['keys']]) if memory['keys'] else visible
        if capability:
            # Keep the exact visible key for episodic recall. Reuse transition
            # statistics under the currently predicted set of effects.
            state = identity(['capabilities', capability, menu])
        behavior = None
        nodes = working['nodes']
        previous = working.pop('previous_decision', None)
        experts = self.pathways.experts
        adviser = None
        next_expert = None
        forecasts = {}
        inquiry = None
        situation = None
        routing = pending_trial = None
        if experts:
            pending = (previous or {}).get('next_expert')
            if pending and item.get('text'):
                correct = pending['guess'] == item['text']
                experts.settle(pending['trace'], previous['scope'], 'continuation',
                               pending['source'], 1. if correct else -1.)
            # Internal reminders can qualify specialist advice, but cannot
            # supply their own answer to a question about a later observation.
            inferred = getattr(self.exploration.get(item['stream']), 'inferred', ())
            working['observed'] = [
                f for f in working['selected'] if f.channel!='sequence' and
                not (f.channel=='symbols' and
                     (f.name.removeprefix('symbol/') in inferred or
                      any(value in inferred for value in f.inputs)))]
            frame = experts.begin(item, working, previous)
            signal_history, cues = experts.challenger.observe(working, previous, scope)
            # A useful sensory forecast can become a new trigger for another
            # specialist. It cannot vote directly on the value of an outcome.
            if signal_history:
                frame['terms'].extend('prior/'+f['key'] for f in signal_history[-1]['forecasts']
                                      if f['p'] > f['base'] and 'expert/'+str(f['id']) in cues)
            allocation = experts.effort.allocate(scope, resources)
            situation = experts.beliefs.observe(frame, scope, previous, working, item, options, allocation, capability=capability)
            frame['allocation'] = allocation
            frame['terms'].extend(allocation['signals'])
            if situation['surprised']:
                frame['terms'].append('observer/unexplained')
            frame['terms'].append('observer/entropy/' + str(round(situation['entropy'])))
        parent = None
        continuation = None
        bindings = working.pop('bindings')
        if options:
            self.world.recall.index(scope, state, working, item['id'], budget)
            if previous and previous['scope'] == scope:
                parent = previous['id']
                self.world.link(previous, state)
                history = previous.get('history', [])[-budget:]
            prior_skill = previous['skill'] if parent else None
            expected = prior_skill[1] if prior_skill and prior_skill[2] else None
            projected = previous.get('transfer') if parent else None
            query = expected or (projected and projected['successor'])
            matches = self.world.recall.matches(scope, state, query, budget)
            if projected:
                self.world.recall.transition(previous, matches, state)
            if expected:
                if expected == state or expected in matches:
                    continuation = prior_skill[2]
                else:
                    self.db.execute('UPDATE live_skills SET failures=failures+1 WHERE id=?', (prior_skill[0],))

            estimates = {a: self.estimate(scope, a, nodes) for a in options}
            self.bind(scope, options, estimates, bindings)
            local_credit = {a: e['value'] for a, e in estimates.items()}
            portable = self.pathways.outcomes.abstractions(nodes)
            completions = {a: self.pathways.outcomes.forecast(scope, a, nodes, e.get('bindings', ()), portable)
                           for a, e in estimates.items()}
            self.sequence_votes(scope, working, estimates, local_credit, completions)
            samples, outcomes, behavior = self.episodes.recent(
                scope, state, options, visible, depth, menu, matches, history, budget)
            proposal = getattr(explorer, 'completion_proposal', None)
            if proposal:
                apply_forecast(proposal, completions)
            if item.get('reset_context'):
                self.intentions.reset(item['stream'])
            intention = None if centralized else self.intentions.prepare(item, scope, proposal, budget)
            if explorer:
                location = anchor(item)
                effects = self.intentions.effects.forecast(item, location)
            if experts:
                imagination = Imagination(experts, situation, scope, allocation, self.world.discount)
                inquiry = imagination.evaluate(options, local_credit)
                for option in options:
                    forecast_frame = dict(frame, terms=list(frame['terms']))
                    if explorer and effects[option]['signal']:
                        # Proposed consequences can qualify advice for this
                        # option only. They never enter sensory history.
                        predicted = effects[option]
                        forecast_frame['terms'].append('prediction/effect/'+predicted['signal'])
                        if predicted['parent']:
                            forecast_frame['terms'].append('prediction/lagged-effect')
                    inquiry_result = inquiry[option]
                    if inquiry_result.get('question'):
                        forecast_frame['terms'].append('prediction/question/'+identity(inquiry_result['question']))
                    if inquiry_result['changed'] > 0:
                        forecast_frame['terms'].append('observer/possible-revision')
                    if inquiry_result['previous_gain'] > 0:
                        forecast_frame['terms'].append('observer/useful-inquiry')
                    completion = completions[option]
                    step = experts.advise(forecast_frame, scope, 'immediate', option, local_credit[option],
                                          estimates[option]['estimates'])
                    finish = experts.advise(forecast_frame, scope, 'completion', option, completion['value'],
                                            completion['local']['predictions'])
                    forecasts[option] = experts.choose(forecast_frame, dict(immediate=step, completion=finish))
                    if inquiry_result['blind'] and inquiry_result['information']>0:
                        # An answer can improve a forecast or make it worse.
                        # This target is never added to the environment reward.
                        gain = inquiry_result['previous_gain'] / 4.
                        question = experts.advise(forecast_frame, scope, 'inquiry', option, gain)
                        forecasts[option]['inquiry'] = question
                        inquiry_result['resolution'] = question['value']
                        inquiry_result['resolution_support'] = sum(r['share'] for r in question['offers'])
                imagination.arbitrate(inquiry, forecasts)
            curiosity = explorer.bonuses(item, options) if explorer and not centralized else None
            if curiosity and not item.get('goal'):
                for option, effect in effects.items():
                    # Prefer informative uncertainty, diminishing with exposure.
                    p = effect['probability']
                    curiosity[option] += p * (1-p) / (1+effect['support'])**.5
            adviser = self.pathways.adviser if experts else None
            context = adviser.prepare(item, scope, previous, inferred) if adviser else None
            repetitions = (self.intentions.effects.repetition(item['stream'], location)
                           if adviser and explorer and not item.get('goal') else None)
            delayed = getattr(explorer, 'delayed', None)
            study = None
            objectives = {}
            if delayed and delayed.mode != 'off' and item.get('sensors') and item.get('timing'):
                study = delayed.study
                proposals = study.prepare(item, getattr(explorer, 'inferred', ()), budget,
                                          active=delayed.mode == 'active',
                                          readings=getattr(explorer, 'senses', 'off') != 'off')
                if delayed.mode == 'active':
                    objectives = proposals
                    if curiosity:
                        for control, exposure in study.exposure.items():
                            curiosity[control] /= (1 + exposure)**.5
            research = getattr(explorer, 'research', None)
            # Exact states include changing sensations and recalled symbols.
            # Pool exposure at the observed location so drift cannot renew the
            # entire exploration allowance on every step. Keep directed
            # experiments separate from the novelty of their first control.
            exposure = None
            tip = getattr(explorer, 'opportunity', None)
            if study and delayed.mode == 'active' and getattr(explorer, 'senses', 'off') == 'active':
                exposure = study.local_visits
            action, plan = self.world.plan(scope, state, options, local_credit,
                                           self.rng, continuation, matches, samples, behavior,
                                           budget=budget, completions=completions, outcomes=outcomes,
                                           history=history, curiosity=curiosity,
                                           direction=getattr(explorer, 'direction', None), resources=resources,
                                           inquiry=inquiry, regulation=allocation if experts else None,
                                           intention=intention, adviser=adviser, context=context,
                                           active=bool(experts and experts.mode == 'active'),
                                           repeats_by_effect=repetitions, study_objectives=objectives,
                                           prospective=study.future if study else None, research=research,
                                           forecast_only=centralized or bool(offers),
                                           exposure=exposure, tip=tip if exposure is not None else None,
                                           recall_objectives=bool(working.get('prospects') and not item.get('goal')))
            if experts:
                answers = experts.inquiries.resolve(scope, situation, plan, forecasts, allocation)
            if body:
                choice = body.central.consider(plan,self.rng,active=centralized,research=research,
                    specialists=forecasts if experts and experts.mode=='active' else None,
                    prospective=study.future if study else None)
                if centralized:
                    action = choice
            if offers:
                action = self.offers.choose(offers,plan,self.rng)
            if experts and (centralized or offers):
                # Keep routing in shadow when Central or an explicit offer
                # comparison already owns this choice.
                routing = dict(central=action,proposed=action,source='',expert=None,
                               probability=0.,advantage=0.,evidence=0.,changed=False,status='shadow')
            elif experts:
                action, routing, pending_trial = experts.observer.rank(
                    frame, scope, action, plan, forecasts, allocation, self.world.utility,
                    experts.mode == 'active', previous.get('trial') if parent else None,
                    bool(behavior and behavior.get('probe')))
                if routing['changed']:
                    # A trial overrides the planner. No dream gets credit for
                    # deciding a choice made by the routing experiment.
                    plan[action]['dream'] = None
            if explorer:
                if study:
                    study.commit(item, action)
                if delayed and delayed.mode != 'off' and item.get('sensors'):
                    delayed.track(item, action, plan[action], state, matches, budget)
                explorer.record(item, action)
                if body:
                    body.central.issue(action)
                self.intentions.effects.issue(item, location, action, effects[action])
            selected = estimates[action]
            if offers:
                selected['offer'] = plan[action]['offer']
            if experts:
                selected['mixture'] = forecasts[action]
                selected['investigation'] = snapshot(situation, action, inquiry[action], plan[action], allocation,
                                                      decision=item['id'], answer=answers.get(action))
                experts.returns.issue(item['id'], parent, scope, selected['investigation'],
                                      item.get('timing') or {}, self.world.discount)
                if 'inquiry' in forecasts[action]:
                    issued = forecasts[action]
                    situation['pending_inquiry']['trace'] = {
                        k:issued[k] for k in ('decision','terms','mode','inquiry','effort')}
            # For a one-step decision keep the original prediction until
            # feedback. Never reconstruct it from what has been learned since.
            sequence = item.get('text') or item.get('symbols')
            if self.sequences and sequence and parent is None and item.get('image') is None:
                selected['sequence_input'] = sequence
                selected['sequence_checks'] = [(p.rule, p.value) for p in working.get('sequence_proposals', ())]
            chosen = plan[action]
            if research:
                audit = purpose(item, action, plan, study, behavior, routing, intention, proposal)
            if adviser:
                routes = sum('path' in row['advice'] for row in plan.values())
                selected['advice'] = chosen['advice']
                # Avoid duplicating cue lists in the public alternatives.
                for row in plan.values():
                    row.pop('advice')
            selected['world'] = dict(recent=chosen['recent'], mean=chosen['mean'], value=chosen['immediate'])
            if chosen['prior_error'] is not None:
                selected['world']['prior_error'] = chosen['prior_error']
            selected['transfer'] = chosen['transfer']
            selected['return_estimate'] = chosen['value']
            selected.update(completion=completions[action], dream=chosen['dream'],
                            planning_work=chosen['planning_work'], rollout=chosen['rollout'],
                            visible=visible, depth=depth, menu=menu)
            strategy = 'offers' if offers else 'planner'
            reason = 'acted'
            winner = None
            skill = plan[action]['skill']
        else:
            plan = {}
            skill = None
            action = 'wait'
            selected = self.estimate(scope, action, nodes)
            wait_estimate = selected['value']
            if experts:
                waiting = experts.advise(frame, scope, 'immediate', action, wait_estimate)
                selected['mixture'] = experts.choose(frame, dict(immediate=waiting))
                advised_wait = waiting['value']
            strategy = 'wait'
            reason = 'no_candidate'
            winner = None
            # Keep the original text ranking in the absence of explicit feedback.
            for candidate in candidates:
                proposal = 'say/' + candidate['text']
                evidence = self.estimate(scope, proposal, [*nodes, 'source/' + candidate['source']])
                # Explicit outcomes gradually supersede the text forecast as a decision signal.
                support = evidence['support']
                expected = evidence['value']
                if experts:
                    if proposal not in forecasts:
                        forecasts[proposal] = experts.advise(frame, scope, 'immediate', proposal, expected)
                    rating = forecasts[proposal]
                    evidence['mixture'] = experts.choose(frame, dict(immediate=rating))
                    advised_support = support + sum(r['share'] for r in rating['offers'])
                    candidate['advised'] = (candidate['score'] + advised_support *
                                            (1+rating['value'])/2) / (1+advised_support)
                usefulness = (1 + expected) / 2
                candidate['score'] = (candidate['score'] + support * usefulness) / (1 + support)
                candidate['credit'] = evidence
            if experts:
                # One prospective proposal per source. A later observation
                # tests the prediction even if KEV elected to stay silent.
                leaders = {}
                for c in sorted(candidates, key=lambda v: v['score'], reverse=True):
                    source = c['source']
                    if source in leaders:
                        continue
                    leaders[source] = c
                    prediction = experts.advise(frame, scope, 'continuation', source,
                                                2 * min(1., max(0., c['score'])) - 1)
                    c['continuation'] = prediction
                    if any(r['share'] for r in prediction['offers']):
                        c['advised'] = (1 + prediction['value']) / 2
                if leaders:
                    lead = max(leaders.values(), key=lambda c: c['score'])
                    next_expert = dict(source=lead['source'], guess=lead['text'],
                                       trace=experts.choose(frame, dict(continuation=lead['continuation'])))
            def reply(field, silence):
                by_text = {}
                for c in candidates:
                    if c[field] > by_text.get(c['text'], {}).get(field, -1):
                        by_text[c['text']] = c
                ranked = sorted(by_text.values(), key=lambda c: c[field], reverse=True)
                if not ranked:
                    return None, 'no_candidate'
                best = ranked[0]
                second = ranked[1][field] if len(ranked) > 1 else 0.
                if best[field] < threshold * (1 + silence):
                    return None, 'below_threshold'
                if best[field] - second < margin:
                    return None, 'ambiguous'
                if now - last_sent.get(best['text'], -1e9) < cooldown:
                    return None, 'cooldown'
                return best, 'emitted'

            winner, reason = reply('score', wait_estimate)
            if experts:
                proposed, alternative = reply('advised', advised_wait)
                central = 'say/' + winner['text'] if winner else 'wait'
                suggestion = 'say/' + proposed['text'] if proposed else 'wait'
                _, routing, _ = experts.observer.decide(
                    frame, scope, central, suggestion, 'reply', None, experts.mode=='active')
                if routing['changed']:
                    winner, reason = proposed, alternative
                    if winner:
                        winner['score'] = winner['advised']
            if winner:
                selected = winner['credit']
                action = 'say/' + winner['text']
                strategy = winner['source']

        if options and intention:
            intention_report = self.intentions.issue(item, scope, intention, action, selected, plan)
        if experts:
            selected['sharing'] = experts.beliefs.issue(situation, action)
        selected['memory'] = self.pathways.working_memory.forecast(memory, visible, action)
        selected['resources'] = resources
        ident = item['id']
        if options:
            self.world.visit(scope, state, action)
        tick = item.get('tick') or self.next_tick()
        self.db.execute("""INSERT INTO live_decisions
            (id,stream,scope,state,action,options,parent,evidence,skill,tick) VALUES (?,?,?,?,?,?,?,?,?,?)""",
                        (ident, item['stream'], scope, state, action, json.dumps(options), parent,
                         json.dumps(selected), skill[0] if skill else None, tick))
        decision_state = dict(id=ident, scope=scope, action=action, state=state, skill=skill,
                              depth=depth, history=[*history, (state, action)],
                              transfer=selected.get('transfer'), tick=tick)
        receipt = dict(decision_id=ident, observation_id=ident, stream=item['stream'],
                       action=action, decision=reason,
                       strategy=strategy, expected_reward=selected.get('world', selected)['value'],
                       alternatives=plan, skill=skill[0] if skill else None,
                       expected_return=plan[action]['value'] if options else None,
                       expected_completion=plan[action]['completion'] if options else None,
                       resources=resources, resource_evidence=working['resource_evidence'],
                       objective=plan[action]['objective'] if options else None,
                       role=selected.get('selected_role'), behavior=behavior,
                       memory=dict(ages=memory['ages'], focus=memory['focus'], expired=memory['expired'],
                                   extended=memory['extended'],
                                   keys=memory['keys'], effect=memory['effect']))
        if options and research:
            receipt['research'] = research.commit(action, plan)
            receipt['purpose'] = audit
        if options and adviser:
            # Record only executed actions, never an imagined continuation.
            decision_state['context_tail'] = [*context['history'][-63:], [context['scene'], action]]
            note = selected['advice']
            receipt['deliberation'] = dict(task=note['task'][:12], span=note['selected'],
                depth=len(context['history']), routes=routes,
                length=len(note.get('path', ())), adjustment=note['adjustment'],
                seen=note['seen'], changed=note['changed'],
                repeat=(repetitions or {}).get(action, 0.))
        if options and intention:
            receipt['intention'] = intention_report
        if selected.get('proposal'):
            receipt['proposal'] = selected['proposal']
        if experts:
            mixture = selected['mixture']
            signals, issued = experts.challenger.issue(frame, action, signal_history, cues,
                                                       resources['memory'], scope=scope)
            decision_state.update(signals=signals, trial=pending_trial)
            receipt['routing_trial'] = routing
            receipt['signal_forecasts'] = [[r['id'], r['p'], r['base'], r['used'],
                                            r['parent'], r['x']] for r in issued]
            mixture['situation'] = situation['state']
            receipt['mixture'] = experts.public(mixture)
            receipt['associations'] = frame['associated']
            decision_state['belief'] = situation
            receipt['belief'] = {k:situation[k] for k in ('state','prior','posterior','unknown','entropy','surprised')}
            receipt['effort'] = allocation
            if inquiry:
                receipt['investigation'] = selected['investigation']
                receipt['futures'] = {a:dict(voi=f['information'], change=f['changed'],
                                            return_estimate=plan[a]['imagined_return'],
                                            terminal=f['terminal'], uncertainty=f['uncertainty'])
                                      for a,f in inquiry.items()}
            decision_state['numeric_outputs'] = experts.outputs(mixture)
            decision_state['specialists'] = experts.fired(mixture)
            if next_expert:
                decision_state['next_expert'] = next_expert
                decision_state['numeric_outputs'].update(experts.outputs(next_expert['trace']))
                decision_state['specialists'].extend(experts.fired(next_expert['trace']))
                receipt['mixture']['forecasts'].update(experts.public(next_expert['trace'])['forecasts'])
            used = (options and centralized and
                    body.central.issued['trust'].get('specialists',0.)>0)
            if experts.mode == 'active' and (used or not routing or routing['changed']):
                decision_state['expert_firings'] = list(dict.fromkeys(
                    r['id'] for f in receipt['mixture']['forecasts'].values()
                    for r in f['specialists'] if r['influence'] > 0))
        return receipt, winner, decision_state

    def sequence_votes(self, scope, working, estimates, credit, completions):
        """Compare relational and literal experience before the normal planner.

        A continuation that matches an available action has one prior vote.
        Subsequent rewards for the same binding adjust it across action names.
        Specific state visits still get precedence in world.plan.
        """
        votes = {}
        for p in working.get('sequence_proposals', ()):
            if p.hits <= p.misses or p.value not in estimates:
                continue
            role = f'roles/sequence/{p.rule}'
            if not any(name == role for name, _, _ in estimates[p.value].get('bindings', ())):
                continue
            total, weight = self.db.execute("""SELECT total,weight FROM live_role_credit
                WHERE scope=? AND relation=? AND slot=0""", (scope, role)).fetchone() or (0., 0.)
            strength = (p.score + total) / (1 + weight)
            if strength > votes.get(p.value, 0.):
                votes[p.value] = strength
                estimates[p.value]['proposal'] = dict(**p.evidence(), strength=strength)
        if not votes:
            return
        # Allocate a single vote across possible bindings. Correlated rules
        # that suggest the same action cannot multiply its weight.
        trust = max(votes.values())
        total = sum(votes.values())
        for action, forecast in completions.items():
            prior = votes.get(action, 0.) / total
            credit[action] += trust * (prior - credit[action])
            forecast['value'] += trust * (prior - forecast['value'])
            forecast['support'] += trust * prior

    def feedback(self, stream, ident, reward, record, terminal=None, success=None, *, intrinsic=False):
        if terminal is not None and type(terminal) is not bool:
            raise ValueError('terminal must be a boolean')
        if success is not None and (type(success) is not bool or terminal is not True):
            raise ValueError('success requires a terminal rating and must be a boolean')
        if type(reward) not in (int, float) or not -1 <= reward <= 1:
            raise ValueError('expected a finite reward in [-1, 1]')
        with self.db:
            # Claim first so concurrent retries see the committed receipt.
            changed = self.db.execute("""UPDATE live_decisions SET reward=?,terminal=?,success=?
                WHERE id=? AND stream=? AND reward IS NULL""", (reward, terminal, success, ident, stream)).rowcount
            row = self.db.execute("""SELECT scope,state,action,options,evidence,skill,feedback_id,reward,tick,terminal,success
                FROM live_decisions WHERE id=? AND stream=?""", (ident, stream)).fetchone()
            if row is None:
                raise KeyError('unknown decision for stream')
            scope, state, action, options, evidence, skill, feedback_id, old_reward, tick, old_terminal, old_success = row
            if not changed:
                if old_reward != reward or old_terminal != terminal or old_success != success:
                    raise ValueError('decision already rated differently')
                payload = self.db.execute('SELECT payload FROM live_events WHERE id=?', (feedback_id,)).fetchone()[0]
                return dict(id=feedback_id, type='live_feedback', **json.loads(payload)), False

            if terminal and self.db.execute(
                    'SELECT 1 FROM live_decisions WHERE parent=? LIMIT 1', (ident,)).fetchone():
                raise ValueError('terminal must end a trajectory; reset before starting another')
            if terminal:
                self.intentions.finish(stream, scope, ident, reward if success is None else (1 if success else -1))
            trace = json.loads(evidence)
            if 'offer' in trace and not intrinsic:
                self.offers.observe(trace['offer'], reward)
            if self.pathways.experts:
                experts = self.pathways.experts
                mixture = trace.get('mixture')
                experts.settle(mixture, scope, 'immediate', action, reward)
                if terminal is None or not json.loads(options):
                    experts.observer.settle(ident, reward)
                if mixture and 'situation' in mixture:
                    experts.beliefs.rate(dict(state=mixture['situation'], sharing=trace.get('sharing')), ident, action,
                                         reward, terminal, stream)
                investigation = trace.get('investigation')
                if investigation:
                    experts.returns.observe(ident, reward, terminal)
                    if terminal is not None:
                        experts.effort.calibrate('terminal',investigation['terminal'],terminal)
                    experts.effort.learn(scope, 'recall', investigation['recall_base'],
                                         investigation['recalled'], reward,
                                         len(investigation['posterior']))
                    learn_answer(experts, scope, investigation, reward)
            progress = 0.
            options = json.loads(options)
            if options:
                if self.sequences and success and trace.get('sequence_input'):
                    checks = [Prediction(rule, value, (), 0, 0) for rule, value in trace['sequence_checks']]
                    self.sequences.learn(stream, trace['sequence_input'], action, checks)
                self.learn_roles(scope, trace, reward, tick)
                self.world.recall.score(scope, trace, reward, tick)
                error, progress = self.world.rate(scope, state, action, reward, trace['world'])
            baseline_loss = (trace['base'] - reward)**2
            gains = {}
            for node, estimate in {'': trace['base'], **trace['estimates']}.items():
                gain = baseline_loss - (estimate - reward)**2
                credit(self.db, 'live_credit', dict(scope=scope, action=action, feature=node),
                       dict(value=reward, weight=1, gain=gain), tick)
                if node:
                    gains[node] = gain
                    self.pathways.attention.feedback(node, gain, progress, tick)
                    if node.startswith('pair/'):
                        pair = int(node.split('/')[1])
                        credit(self.db, 'pathway_returns', dict(id=pair), dict(gain=gain, weight=1), tick)
                        self.pathways.memory.review(pair)

            learned_skill = episode = None
            if options:
                if intrinsic and not (trace.get('advice') or {}).get('goal'):
                    self.pathways.adviser.settle(trace.get('advice'), action, reward, tick, 1.)
                episode = self.episodes.resolve(ident, terminal, trace, action, reward, success, tick)
                if terminal:
                    learned_skill = episode['learned_skill']
                elif not intrinsic:
                    # A novel observation can inform planning without counting
                    # the entire path leading to it as a successful skill.
                    learned_skill = self.world.skill_credit.update(
                        scope, ident, reward, trace.get('resources', {}).get('credit'))
                if not intrinsic and reward < 0 and terminal is None and episode is None:
                    # Legacy clients may issue only individual ratings.
                    if skill is not None:
                        self.world.skill_credit.penalize(ident, skill)
                    if len(options) > 1:
                        self.db.execute('INSERT OR IGNORE INTO live_reflection VALUES (?,?)', (ident, error))
            else:
                saved = trace.get('memory')
                gain = self.pathways.working_memory.learn(saved, action, reward, tick=tick)
                if saved:
                    self.pathways.resources.record(saved['scope'], 'memory', gain,
                                                   len(saved['predictions']) / 16, tick)
            # Seek specializations when a general expectation is contradicted.
            expected = trace.get('world', trace)['value']
            if reward * expected <= 0:
                reusable = [name for name in gains if not name.startswith('source/')]
                self.pathways.memory.remember(reusable, abs(reward - expected))
            event = record('live_feedback', dict(stream=stream, decision_id=ident, action=action,
                           reward=reward, terminal=terminal, success=success, episode=episode,
                           expected_reward=expected, gains=gains,
                           learned_skill=learned_skill), commit=False)
            self.db.execute('UPDATE live_decisions SET feedback_id=? WHERE id=?', (event['id'], ident))
            return event, True

    def status(self):
        return {name: self.db.execute(f'SELECT count(*) FROM {table}').fetchone()[0]
                for name, table in (('decisions','live_decisions'), ('transitions','live_edges'),
                                    ('skills','live_skills'), ('roles','live_role_credit'), ('pending_reflection','live_reflection'),
                                    ('transform_hypotheses','live_transforms'),
                                    ('compositions','live_compositions'), ('recall_cues','live_recall_quality'),
                                    ('retention_cues','live_retention'), ('step_returns','live_returns'),
                                    ('pending_credit','live_credit_pending'),
                                    ('outcome_features','live_outcome_credit'),
                                    ('resource_estimates','live_resource_evidence'),
                                    ('learned_distinctions','live_distinctions'))}
