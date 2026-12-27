"""Prospective decisions and delayed, once-only credit for live behavior."""
import json
import random

from .live_credit import add_clock, credit
from .live_context import Episodes
from .live_features import identity
from .live_world import LiveWorld
from .prerequisites import apply_forecast
from .sequence_rules import Prediction


class LiveDecisions:
    def __init__(self, db, pathways, sequences=None):
        self.db = db
        self.pathways = pathways
        self.sequences = sequences
        self.world = LiveWorld(db)
        self.exploration = {}
        self.rng = random.Random(0)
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
        behavior = None
        nodes = working['nodes']
        previous = working.pop('previous_decision', None)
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
            explorer = self.exploration.get(item['stream'])
            proposal = getattr(explorer, 'completion_proposal', None)
            if proposal:
                apply_forecast(proposal, completions)
            curiosity = explorer.bonuses(item, options) if explorer else None
            action, plan = self.world.plan(scope, state, options, local_credit,
                                           self.rng, continuation, matches, samples, behavior,
                                           budget=budget, completions=completions, outcomes=outcomes,
                                           history=history, curiosity=curiosity,
                                           direction=getattr(explorer, 'direction', None), resources=resources)
            if explorer:
                explorer.record(item, action)
            selected = estimates[action]
            # For a one-step decision keep the original prediction until
            # feedback. Never reconstruct it from what has been learned since.
            sequence = item.get('text') or item.get('symbols')
            if self.sequences and sequence and parent is None and item.get('image') is None:
                selected['sequence_input'] = sequence
                selected['sequence_checks'] = [(p.rule, p.value) for p in working.get('sequence_proposals', ())]
            chosen = plan[action]
            selected['world'] = dict(recent=chosen['recent'], mean=chosen['mean'], value=chosen['immediate'])
            if chosen['prior_error'] is not None:
                selected['world']['prior_error'] = chosen['prior_error']
            selected['transfer'] = chosen['transfer']
            selected['return_estimate'] = chosen['value']
            selected.update(completion=completions[action], dream=chosen['dream'],
                            planning_work=chosen['planning_work'], rollout=chosen['rollout'],
                            visible=visible, depth=depth, menu=menu)
            strategy = 'planner'
            reason = 'acted'
            winner = None
            skill = plan[action]['skill']
        else:
            plan = {}
            skill = None
            action = 'wait'
            selected = self.estimate(scope, action, nodes)
            strategy = 'wait'
            reason = 'no_candidate'
            winner = None
            # Keep the original text ranking in the absence of explicit feedback.
            for candidate in candidates:
                proposal = 'say/' + candidate['text']
                evidence = self.estimate(scope, proposal, [*nodes, 'source/' + candidate['source']])
                # Explicit outcomes gradually supersede the text forecast as a decision signal.
                support = evidence['support']
                usefulness = (1 + evidence['value']) / 2
                candidate['score'] = (candidate['score'] + support * usefulness) / (1 + support)
                candidate['credit'] = evidence
            by_text = {}
            for candidate in candidates:
                if candidate['score'] > by_text.get(candidate['text'], {}).get('score', -1):
                    by_text[candidate['text']] = candidate
            ranked = sorted(by_text.values(), key=lambda c: c['score'], reverse=True)
            if ranked:
                best = ranked[0]
                second = ranked[1]['score'] if len(ranked) > 1 else 0.
                if best['score'] < threshold * (1 + selected['value']):
                    reason = 'below_threshold'
                elif best['score'] - second < margin:
                    reason = 'ambiguous'
                elif now - last_sent.get(best['text'], -1e9) < cooldown:
                    reason = 'cooldown'
                else:
                    winner = best
                    selected = winner['credit']
                    action = 'say/' + winner['text']
                    strategy = winner['source']
                    reason = 'emitted'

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
        if selected.get('proposal'):
            receipt['proposal'] = selected['proposal']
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
            trace = json.loads(evidence)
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
