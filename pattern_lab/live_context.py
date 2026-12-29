"""Short-lived activations and outcome evidence for the live learner."""
from collections import defaultdict
import json
import math

from .live_features import identity
from .live_credit import add_clock, credit


class WorkingMemory:
    """Keep a small set of absent signals in each stream's existing working set."""

    def __init__(self, db, capacity):
        self.db = db
        self.capacity = capacity
        db.executescript("""
            CREATE TABLE IF NOT EXISTS live_retention (
                scope TEXT, cue TEXT, gain REAL, samples INTEGER,
                PRIMARY KEY(scope,cue));
            CREATE TABLE IF NOT EXISTS live_cue_models (
                scope TEXT, visible TEXT, action TEXT, cue TEXT, total REAL, samples INTEGER,
                PRIMARY KEY(scope,visible,action,cue));
        """)

        for table in ('live_retention', 'live_cue_models'):
            add_clock(db, table)

    def advance(self, item, prior, selected, sensors, capacity=None, tick=0):
        capacity = capacity or self.capacity
        # No evaluator information enters here. All input channels have the
        # same opportunity to leave a trace when an observation disappears.
        scope = json.dumps([item.get('goal'), 'actions' if item.get('actions') else 'stream'])
        old = prior.get('memory', {}) if prior else {}
        if old.get('scope') != scope:
            old = {}
        linked = bool(item.get('actions') and prior and
                      (prior.get('decision') or {}).get('scope') == scope)
        now = {key: identity(item[key]) for key in ('image', 'text', 'symbols', 'sensors')
               if item.get(key) is not None}
        channels = dict(old.get('channels', {}))
        channels.update(now)
        present = {f.name for f in selected if f.channel != 'goal'}
        # Only real observations can refresh a cue. Recalling it cannot
        # refresh its own age or produce a chain of memories of memories.
        missing = {'held/' + k + '/' + v for k, v in channels.items() if k not in now}
        candidates = {cue: age + 1 for cue, age in old.get('ages', {}).items()
                      if not cue.startswith('held/') or cue in missing}
        for cue in missing:
            candidates.setdefault(cue, 1)
        for node in old.get('present', ()):
            candidates.setdefault('trace/' + node, 1)
        for node in present:
            candidates.pop('trace/' + node, None)
        stats = {}
        visible_signals = {'held/' + k + '/' + v for k, v in now.items()}
        lookup = visible_signals | candidates.keys()
        if lookup:
            marks = ','.join('?' for _ in lookup)
            for cue, gain, count, last in self.db.execute(
                    f'SELECT cue,gain,samples,tick FROM live_retention WHERE scope=? AND cue IN ({marks})',
                    (scope, *lookup)):
                factor = .995 ** max(0, tick - last)
                stats[cue] = gain * factor, count * factor
        active = []
        for cue, age in candidates.items():
            gain, count = stats.get(cue, (0., 0))
            # A cue that repeatedly improves prospective return estimates can
            # survive until resolution. Weak cues compete by recency and fade.
            support = gain / math.sqrt(1 + count)
            sustained = support > 1
            lifetime = math.sqrt(capacity) * (1 + max(0., support)) / (1 + max(0., -support))
            # A whole input channel that disappeared during a linked task
            # may be needed at its end. Let it compete for a slot until a
            # replacement, a boundary, or evidence that it hurts predictions.
            pending = linked and cue in missing and support >= -1
            if sustained or pending or age <= max(1., lifetime):
                priority = support + 1 / age + int(cue.startswith('held/'))
                active.append((priority, cue, age, sustained))
        chosen = sorted(active, reverse=True)[:capacity]
        ages = {cue: age for _, cue, age, _ in chosen}
        channels = {k: v for k, v in channels.items()
                    if k in now or 'held/' + k + '/' + v in ages}
        focus = sorted(cue for _, cue, _, sustained in chosen if sustained)
        # A recent action's observed effect can distinguish two otherwise
        # identical situations. Stationary readings give no direction evidence.
        effect = old.get('effect')
        if old.get('scope') == scope and item.get('actions') and len(prior['sensors']) == len(sensors):
            changes = [(i, (b > a) - (b < a))
                       for i, (a, b) in enumerate(zip(prior['sensors'], sensors)) if a != b]
            if changes and prior.get('decision'):
                effect = 'effect/' + identity(prior['decision']['action']) + '/' + identity(changes)
        else:
            effect = None
        # Keep incidental traces available for graded recall without splitting
        # the exact transition graph on every change in attention.
        keys = sorted(missing.intersection(ages))
        if effect:
            keys.append(effect)
        extended = sorted(cue for cue, age in ages.items() if age > math.sqrt(capacity))
        # An established cue can conflict with a different remembered
        # value even on the step where it is still visible. This check does
        # not turn every changing sensor reading into a mandatory match.
        recognized = sorted(cue for cue in visible_signals if cue in stats
                            and stats[cue][0] > math.sqrt(1 + stats[cue][1]))
        return dict(scope=scope, goal=item.get('goal'), channels=channels, present=sorted(present), ages=ages,
                    focus=focus, effect=effect, keys=keys, capacity=capacity, tick=tick,
                    extended=extended, recognized=recognized,
                    expired=sum(1 for cue in candidates if cue not in ages))

    def forecast(self, memory, visible, action):
        cues = list(memory['ages'])
        if not cues:
            return None
        marks = ','.join('?' for _ in range(len(cues)+1))
        rows = self.db.execute(f"""SELECT cue,total,samples,tick FROM live_cue_models
            WHERE scope=? AND visible=? AND action=? AND cue IN ({marks})""",
                               (memory['scope'], visible, action, '', *cues))
        estimates = {}
        for cue, total, n, last in rows:
            factor = .995 ** max(0, memory['tick'] - last)
            estimates[cue] = total * factor / (1 + n * factor)
        base = estimates.get('', 0.)
        return dict(scope=memory['scope'], visible=visible, base=base, extended=memory['extended'],
                    predictions={cue: estimates.get(cue, base) for cue in cues})

    def learn(self, forecast, action, value, old_value=None, tick=0):
        """Score frozen predictions, replacing any provisional return exactly."""
        if not forecast:
            return 0.
        scope, visible, base = forecast['scope'], forecast['visible'], forecast['base']
        increment = int(old_value is None)
        change = value - (old_value or 0.)
        predictions = forecast['predictions']
        for cue in ('', *predictions):
            credit(self.db, 'live_cue_models',
                   dict(scope=scope, visible=visible, action=action, cue=cue),
                   dict(total=change, samples=increment), tick, decay=.995)
        improvement = 0.
        for cue, prediction in predictions.items():
            gain = (base-value)**2 - (prediction-value)**2
            improvement += gain
            if old_value is not None:
                gain -= (base-old_value)**2 - (prediction-old_value)**2
            credit(self.db, 'live_retention', dict(scope=scope, cue=cue),
                   dict(gain=gain, samples=increment), tick, decay=.995)
        return improvement / max(1, len(predictions))


class Episodes:
    """Revisable efficiency returns, terminal outcomes and habit evidence."""

    def __init__(self, db, pathways, world):
        self.db, self.pathways = db, pathways
        self.budget, self.discount = world.budget, world.discount
        self.recall = world.recall
        self.skills = world.skill_credit
        db.executescript("""
            CREATE TABLE IF NOT EXISTS live_returns (
                decision INTEGER PRIMARY KEY, endpoint INTEGER, scope TEXT,
                state TEXT, action TEXT, value REAL);
            CREATE INDEX IF NOT EXISTS live_return_window ON live_returns(scope,state,decision DESC);
            CREATE INDEX IF NOT EXISTS live_return_endpoint ON live_returns(endpoint,decision DESC);
        """)
        columns = {r[1] for r in db.execute('PRAGMA table_info(live_returns)')}
        for column in ('outcome INTEGER', 'stage INTEGER', 'menu TEXT', 'visible TEXT', 'surprise REAL'):
            if column.split()[0] not in columns:
                db.execute('ALTER TABLE live_returns ADD COLUMN ' + column)
        if 'outcome' not in columns:
            db.execute("""UPDATE live_returns SET outcome=(SELECT (reward>0)-(reward<0)
                FROM live_decisions WHERE id=live_returns.endpoint AND terminal=1)""")
        db.executescript("""
            CREATE TABLE IF NOT EXISTS live_credit_pending (
                endpoint INTEGER PRIMARY KEY, cursor INTEGER NOT NULL, budget INTEGER NOT NULL);
            CREATE INDEX IF NOT EXISTS live_return_surprise
                ON live_returns(endpoint,surprise DESC,decision DESC) WHERE surprise IS NOT NULL;
            CREATE INDEX IF NOT EXISTS live_return_stage ON live_returns(scope,menu,stage,decision DESC);
            CREATE INDEX IF NOT EXISTS live_return_menu ON live_returns(scope,menu,decision DESC);
            CREATE INDEX IF NOT EXISTS live_return_scene ON live_returns(scope,visible,decision DESC);
            CREATE INDEX IF NOT EXISTS live_return_action ON live_returns(scope,state,action,decision DESC);
            CREATE INDEX IF NOT EXISTS live_visit_window
                ON live_decisions(scope,state,action,id DESC,terminal,success,reward);
            CREATE INDEX IF NOT EXISTS live_rating_window ON live_decisions(scope,state,id DESC);
        """)

    @staticmethod
    def pressure(samples, actions, source):
        n = sum(map(len, samples.values()))
        if not n or len(actions) < 2:
            return None
        dominant = max(samples, key=lambda a: len(samples[a]))
        values = samples[dominant]
        share = len(values) / n
        failures = sum(value < 0 for value in values)
        excess = max(0., share - 1 / len(actions) - 1 / math.sqrt(n))
        return dict(action=dominant, samples=n, share=share, failures=failures,
                    pressure=excess * failures / len(values), source=source,
                    exposure={a: len(v) for a, v in samples.items()})

    def recent(self, scope, state, actions, visible, stage, menu, matches, history, budget):
        # Only local experience enters the value estimate. Broader evidence
        # can request exploration, never manufacture a visit or a payoff.
        samples, outcomes = defaultdict(list), defaultdict(list)
        signals = []
        seen = set()
        rows = self.db.execute("""SELECT endpoint,action,value,outcome FROM live_returns
            WHERE scope=? AND state=? ORDER BY decision DESC LIMIT ?""", (scope, state, budget * 2))
        for end, action, value, outcome in rows:
            # Preserve distinct choices at the same state. Taking a different
            # exit later must not hide earlier repeated attempts.
            if (end, action) not in seen and action in actions:
                seen.add((end, action))
                samples[action].append(value)
                if outcome:
                    outcomes[action].append(outcome)
                if len(seen) == budget:
                    break
        signals.append(self.pressure(outcomes, actions, 'episode'))
        if not seen:
            ratings = defaultdict(list)
            for action, value in self.db.execute("""SELECT action,reward FROM live_decisions
                WHERE scope=? AND state=? AND reward IS NOT NULL AND terminal IS NULL
                ORDER BY id DESC LIMIT ?""", (scope, state, budget)):
                if action in actions:
                    ratings[action].append(value)
            signals.append(self.pressure(ratings, actions, 'rating'))

        # Stage and visible-state cohorts can expose a habit even when each
        # individual cue, room or starting point has only been seen once.
        cohorts = [('scene', 'visible=?', (visible,)),
                   ('stage', 'menu=? AND stage=?', (menu, stage)),
                   ('scope', 'menu=?', (menu,))]
        groups = []
        for source, where, params in cohorts:
            rows = self.db.execute(f"""SELECT endpoint,action,outcome FROM live_returns
                WHERE scope=? AND {where} ORDER BY decision DESC LIMIT ?""",
                                   (scope, *params, budget * 3))
            groups.append((source, rows))
        if matches:
            donors = sorted(matches, key=lambda s: -matches[s][0])[:max(1, int(math.sqrt(budget)))]
            # Bound each index scan before combining donors, even with a
            # very long history of the same states.
            similar = []
            for donor in donors:
                similar.extend(self.db.execute("""SELECT decision,endpoint,action,outcome FROM live_returns
                    WHERE scope=? AND state=? ORDER BY decision DESC LIMIT ?""",
                                               (scope, donor, budget)))
            groups.append(('similar', (row[1:] for row in sorted(similar, reverse=True)[:budget*3])))
        for source, rows in groups:
            group, episodes = defaultdict(list), set()
            for endpoint, action, result in rows:
                # A repeated action counts once per episode for each cohort.
                if result and action in actions and (endpoint, action) not in episodes:
                    group[action].append(result)
                    episodes.add((endpoint, action))
                    if len(episodes) == budget:
                        break
            signal = self.pressure(group, actions, source)
            if signal:
                local = outcomes.get(signal['action'], ())
                # Reliable local wins outrank a general history of failures.
                signal['pressure'] *= (1 + sum(v < 0 for v in local)) / (1 + len(local))
                signals.append(signal)

        looping = defaultdict(int)
        for earlier, action in history:
            if earlier == state and action in actions:
                looping[action] += 1
        n = sum(looping.values())
        if n >= 2 and len(actions) > 1:
            repeated = max(looping, key=looping.get)
            share = looping[repeated] / n
            wins = sum(x > 0 for x in outcomes.get(repeated, ()))
            # Recurrence before the outcome is known is a reason to probe,
            # never a synthetic loss. Successful repetition suppresses it.
            pressure = max(0., share - 1 / len(actions) - 1 / math.sqrt(n)) / (2 + wins)
            signals.append(dict(action=repeated, samples=n, share=share, failures=0,
                                pressure=pressure, source='loop', exposure=dict(looping)))
        signals = [s for s in signals if s]
        best = max(signals, key=lambda s: s['pressure'], default=None)
        if best:
            best['levels'] = {s['source']: s['pressure'] for s in signals}
        return samples, outcomes, best

    def resolve(self, ident, terminal, trace, action, reward, success, tick):
        """Do one bounded pass now. The next cursor commits with the credited steps."""
        if terminal:
            outcome = (1 if success else -1) if success is not None else (reward > 0) - (reward < 0)
            limit = trace.get('resources', {}).get('credit', self.budget)
            return self._page(ident, ident, outcome, limit)
        row = self.db.execute("""SELECT r.endpoint,r.outcome,p.cursor,p.budget
            FROM live_returns r LEFT JOIN live_credit_pending p ON p.endpoint=r.endpoint
            WHERE r.decision=?""", (ident,)).fetchone()
        if not row:
            # If the final outcome has not reached this decision yet,
            # its later pass will see this rating in the journal.
            if terminal is None:
                saved = trace.get('memory')
                benefit = self.pathways.working_memory.learn(saved, action, reward, tick=tick)
                if saved:
                    self.pathways.resources.record(saved['scope'], 'memory', benefit,
                                                   len(saved['predictions']) / 16, tick)
            return None
        endpoint, outcome, cursor, limit = row
        # A late reward affects only this step and its predecessors. Restart
        # at the newest dirty step, keeping any older unprocessed work.
        first = max(ident, cursor or ident)
        limit = limit or trace.get('resources', {}).get('credit', self.budget)
        return self._page(endpoint, first, outcome, limit)

    def pending(self):
        return self.db.execute('SELECT 1 FROM live_credit_pending LIMIT 1').fetchone() is not None

    def resume(self, endpoint=None):
        """Caller owns the transaction containing all updates and the next cursor."""
        where = '' if endpoint is None else 'WHERE p.endpoint=?'
        row = self.db.execute(f"""SELECT p.endpoint,p.cursor,r.outcome,p.budget
            FROM live_credit_pending p JOIN live_returns r ON r.decision=p.endpoint
            {where} ORDER BY p.endpoint LIMIT 1""", () if endpoint is None else (endpoint,)).fetchone()
        return self._page(*row) if row else None

    def _page(self, endpoint, first, outcome, limit):
        # Only already-linked decisions share an endpoint. Global IDs can
        # interleave many streams, so never infer a parent from adjacent IDs.
        tail = self.db.execute("""SELECT decision,value FROM live_returns
            WHERE endpoint=? AND decision>? ORDER BY decision LIMIT 1""", (endpoint, first)).fetchone()
        following, value = tail or (None, 0.)
        cursor = first
        fresh, extension, next_step = 0, None, None
        improvement = 0.
        memory_gain, extended_gain = [], []
        self._clear_reflection(endpoint)
        length, = self.db.execute("""SELECT coalesce(json_extract(evidence,'$.depth'),1)
            FROM live_decisions WHERE id=?""",(endpoint,)).fetchone()
        length = max(1,length)
        for index in range(limit):
            decision = cursor
            row = self.db.execute("""SELECT d.parent,d.scope,d.state,d.action,d.reward,d.evidence,
                    d.options,d.terminal,d.tick,d.stream,r.value,r.endpoint
                FROM live_decisions d LEFT JOIN live_returns r ON r.decision=d.id
                WHERE d.id=?""", (decision,)).fetchone()
            cursor, scope, state, option, local, data, options, boundary, clock, stream, prior, owner = row
            if owner is not None and owner != endpoint:
                raise ValueError('Decision belongs to a different completed episode')
            value = (local or 0.) + self.discount * value
            step = json.loads(data)
            saved = step.get('memory')
            if saved and outcome:
                baseline = (saved['base'] - outcome)**2
                for cue, prediction in saved['predictions'].items():
                    gain = baseline - (prediction - outcome)**2
                    memory_gain.append(gain)
                    if cue in saved.get('extended', ()):
                        extended_gain.append(gain)
            surprise = None
            if outcome and outcome < 0 and len(json.loads(options)) > 1:
                surprise = abs(step.get('return_estimate', 0.) - value)
            if owner is None:
                if not fresh:
                    extension, next_step, newest_tick = decision, following, clock
                fresh += 1
                self.db.execute("""INSERT INTO live_returns
                    (decision,endpoint,scope,state,action,outcome,stage,menu,visible,value,surprise)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                    (decision, endpoint, scope, state, option, outcome, step.get('depth'),
                     step.get('menu'), step.get('visible'), value, surprise))
                # An individual rating may have requested replay before the
                # terminal result arrived. Supersede it in this transaction.
                self.db.execute('DELETE FROM live_reflection WHERE decision_id=?', (decision,))
                self.db.execute('DELETE FROM live_alternatives WHERE origin=?', (decision,))
                previous = local if boundary is None else None
                if previous is not None and previous < 0:
                    self.skills.undo_provisional(decision)
                # A long request is one terminal observation. Allocate its
                # mass over actual parents, independent of page boundaries.
                weight = 1.
                if outcome:
                    progress = self.db.execute('SELECT observed FROM intent_progress WHERE decision=?',
                                               (decision,)).fetchone()
                    # Do not punish a confirmed local transition as heavily
                    # as an actual prediction failure on an unsuccessful path.
                    factor = .5 if progress and progress[0] and outcome < 0 else 1.
                    distance = max(0,length-(step.get('depth') or 1))
                    weight = factor * (1-self.discount) * self.discount**distance / (1-self.discount**length)
                improvement += self._teach(scope, option, step, outcome, previous, clock, weight, endpoint)
                if self.pathways.experts:
                    self.pathways.experts.observer.settle(decision, outcome)
            elif prior != value:
                self.db.execute('UPDATE live_returns SET value=?,surprise=? WHERE decision=?',
                                (value, surprise, decision))
            if prior != value:
                immediate = step.get('world', {}).get('value', 0.)
                predicted = step.get('rollout', immediate)
                gain = (immediate - value)**2 - (predicted - value)**2
                old_gain = None if prior is None else (immediate - prior)**2 - (predicted - prior)**2
                self.pathways.resources.record(scope, 'planning', gain,
                                               step.get('planning_work', 1.), clock, prior=old_gain)
            following = decision
            if cursor is None:
                break
        skill = self.skills.complete(scope, endpoint, outcome, extension, next_step, fresh)
        if fresh:
            self.pathways.resources.record(scope, 'credit', improvement / fresh, fresh / 32, newest_tick)
        if cursor is not None:
            self.db.execute('INSERT OR REPLACE INTO live_credit_pending VALUES (?,?,?)',
                            (endpoint, cursor, limit))
        else:
            self.db.execute('DELETE FROM live_credit_pending WHERE endpoint=?', (endpoint,))
            candidate = self._most_surprising(endpoint)
            if candidate:
                self.db.execute('INSERT OR REPLACE INTO live_reflection VALUES (?,?)', candidate)
        return dict(stream=stream, endpoint=endpoint, outcome=outcome, credited=index + 1, newly_credited=fresh,
                    learned_skill=skill, earliest_return=value, pending=cursor is not None, truncated=False,
                    cue_forecasts=len(memory_gain), extended_forecasts=len(extended_gain),
                    cue_gain=sum(memory_gain)/len(memory_gain) if memory_gain else None,
                    extended_gain=sum(extended_gain)/len(extended_gain) if extended_gain else None)

    def _most_surprising(self, endpoint):
        return self.db.execute("""SELECT decision,surprise FROM live_returns
            WHERE endpoint=? AND surprise IS NOT NULL
            ORDER BY surprise DESC,decision DESC LIMIT 1""", (endpoint,)).fetchone()

    def _clear_reflection(self, endpoint):
        previous = self._most_surprising(endpoint)
        if previous:
            self.db.execute('DELETE FROM live_reflection WHERE decision_id=?', (previous[0],))
            self.db.execute('DELETE FROM live_alternatives WHERE origin=?', (previous[0],))

    def _teach(self, scope, option, step, outcome, previous, clock, weight=1., endpoint=None):
        """Teach completion exactly once, even when efficiency is revised later."""
        saved = step.get('memory')
        benefit = self.pathways.working_memory.learn(saved, option, outcome or 0, previous, clock)
        if saved:
            old_gain = None
            if previous is not None:
                old_gain = sum((saved['base']-previous)**2 - (p-previous)**2
                               for p in saved['predictions'].values()) / len(saved['predictions'])
            self.pathways.resources.record(scope, 'memory', benefit,
                                           len(saved['predictions']) / 16, clock, prior=old_gain)
        if not outcome:
            return 0.
        if (step.get('advice') or {}).get('goal'):
            self.pathways.adviser.settle(step['advice'], option, outcome, clock, weight)
        if self.pathways.experts:
            self.pathways.experts.settle(step.get('mixture'), scope, 'completion', option, outcome,
                                         mass=weight, outcome_id=endpoint)
        completion = step.get('completion')
        improvement = self.pathways.outcomes.learn(scope, option, completion, outcome, clock, weight)
        if completion and completion['value'] * outcome <= 0:
            # An early move may have a predictable cost but a surprising outcome.
            features = list(completion['local']['predictions'])
            self.pathways.memory.remember(features, abs(completion['value'] - outcome))
        if (step.get('dream') or {}).get('decisive'):
            self._judge_dream(scope, outcome, clock)
        if step.get('transfer'):
            self._judge_transfer(scope, step['transfer'], outcome, clock)
        return improvement

    def _judge_dream(self, scope, outcome, tick):
        # Only actual use of a proposal may change confidence in reflection.
        credit(self.db, 'live_dream_quality', dict(scope=scope),
               dict(gain=outcome, samples=1), tick, decay=.995)

    def _judge_transfer(self, scope, transfer, outcome, tick):
        predicted = transfer.get('completion')
        if predicted is None:
            return
        gain = outcome**2 - (predicted - outcome)**2
        self.recall.learn(scope, transfer, gain, tick)
