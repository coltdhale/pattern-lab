"""A live learner in memory. The supervisor alone sees the world and its labels."""
import asyncio
from collections import Counter
from itertools import combinations
import json
import math
import sqlite3
import sys

from .associations import Associations
from .isolation import confine, encoded, receive, send, MAX_MEMORY
from .live import LiveEngine
from .research import Research
from .consequences import encounter
from .embodiment import BodyMemory, embodied, context as body_context
from .replicas import rehearse
from .delayed_recall import DelayedRecall
from .live_arithmetic import freeze
from .network_view import projection, stats
from .self_direction import Direction, relations
from .episodic import EpisodicMemory
from .prerequisites import Prerequisites
from .expert_library import PACKET_BYTES
from .checkpoint_pages import load_database, send_database


def retire_receipts(db, keep=8192, *, open_task=None):
    """The resident has no late external ratings. Bound recall for continuous streams.

    Preserve the learned graph, utilities, skill counts and latest tick. The
    supervisor holds the full audit history independently of this recall window.
    """
    if db.execute('SELECT 1 FROM live_credit_pending LIMIT 1').fetchone():
        return
    # After 4,096 decisions a single cue vote carries < 2e-9 weight.
    latest = db.execute('SELECT tick FROM live_decisions ORDER BY id DESC LIMIT 1').fetchone()
    if latest:
        db.execute('DELETE FROM live_cue_models WHERE tick<? AND samples<=2',
                   (latest[0]-4096,))
    # Index the last 2,048 playground observations for similarity searches.
    # The exact transition graph remains available when scenes recur.
    first_scene = db.execute("""SELECT id,scope FROM live_decisions WHERE stream='playground'
                                ORDER BY id DESC LIMIT 1 OFFSET 2047""").fetchone()
    if first_scene:
        seen, scope = first_scene
        db.execute('DELETE FROM live_state_keys WHERE scope=? AND seen<?', (scope,seen))
    first = db.execute('SELECT id FROM live_decisions ORDER BY id DESC LIMIT 1 OFFSET ?',
                       (keep-1,)).fetchone()
    if first:
        # An open exploration stream can span thousands of interleaved
        # exercises. Only keep parent references within the recall window.
        boundary = db.execute("""SELECT id FROM live_decisions
            WHERE id<=? AND parent IS NULL ORDER BY id DESC LIMIT 1""", first).fetchone()
        if boundary is None or first[0]-boundary[0] > 1024:
            boundary = first
        if open_task is not None:
            boundary = (min(boundary[0], open_task),)
        db.execute('UPDATE live_decisions SET parent=NULL WHERE id>=? AND parent<?',
                   (boundary[0], boundary[0]))
        for table, key in [('live_skill_votes','endpoint'), ('live_skill_votes','start'),
                           ('live_returns','endpoint'), ('live_returns','decision'),
                           ('live_reflection','decision_id'), ('live_alternatives','origin'),
                           ('live_provisional_failures','decision'), ('live_decisions','id')]:
            db.execute(f'DELETE FROM {table} WHERE {key}<?', boundary)
    db.execute('''DELETE FROM pathway_experiences WHERE rowid IN (
        SELECT rowid FROM pathway_experiences ORDER BY surprise DESC, rowid DESC LIMIT -1 OFFSET 2048)''')


class Exploration:
    """Share exposure across changing memories, lighting and action menus."""

    relations = staticmethod(relations)

    def __init__(self, db, direction=None):
        self.direction = direction
        self.db = db
        db.execute("""CREATE TABLE IF NOT EXISTS play_exposure (
            context TEXT, action TEXT, visits INTEGER, PRIMARY KEY(context,action))""")
        db.execute("""CREATE TABLE IF NOT EXISTS play_predictions (
            context TEXT, action TEXT, expected TEXT, fast REAL, slow REAL,
            trials INTEGER, hits INTEGER, PRIMARY KEY(context,action))""")
        db.execute('CREATE TABLE IF NOT EXISTS play_frames (id INTEGER PRIMARY KEY, nodes TEXT, action TEXT)')
        self.pending = None
        self.opportunity = None
        self.senses = 'off'
        self.research = None
        self.body = None

    def context(self, item):
        if embodied(item):
            return body_context(item['sensors'])
        if self.senses != 'off' and item.get('sensors'):
            # Fine readings stay available to the sensory learner. Otherwise
            # each small change creates an entirely new exploration history.
            return json.dumps([min(15, int(x*16)) for x in item['sensors']])
        return json.dumps(item.get('sensors') or item.get('symbols') or item.get('image'))

    @staticmethod
    def progress(fast, slow, trials):
        # Require a falling error rate. Discount short runs and erratic effects.
        return max(0., slow-fast) * (1-fast) * trials/(trials+2)

    def bonuses(self, item, options):
        def counts(key):
            return dict(self.db.execute('SELECT action,visits FROM play_exposure WHERE context=?', (key,)))
        local = counts(self.context(item))
        general = counts('')
        recent = dict(self.db.execute('SELECT action,count(*) FROM play_frames GROUP BY action'))
        if self.direction:
            self.direction.prepare(item, options, recent)
        gains = {a: self.progress(fast, slow, n) for a,fast,slow,n in self.db.execute(
            'SELECT action,fast,slow,trials FROM play_predictions WHERE context=?',
            (self.context(item),))}
        # Encourage trying a rarely available control, even if most observations
        # have never repeated exactly. The planner can still choose a familiar one.
        trials = math.log(2 + sum(local.values()))
        # A control first introduced late in life can otherwise monopolize
        # exploration until it catches up with years of accumulated exposure.
        bonuses = {a: (math.sqrt(trials / (1 + local.get(a, 0))) +
                    1 / math.sqrt(1 + general.get(a, 0))) / math.sqrt(1 + recent.get(a, 0))
                   + gains.get(a, 0.) for a in options}
        # Active study scores the tip separately from local novelty.
        if self.opportunity and not (self.senses == 'active' and
                                     getattr(self, 'delayed', None) and self.delayed.mode == 'active'
                                     and item.get('sensors') and item.get('timing')):
            bonuses[self.opportunity['first']] += self.opportunity['bonus']
        return bonuses

    def record(self, item, action):
        key = (self.context(item), action)
        prior = self.db.execute("""SELECT expected,fast,slow,trials,hits FROM play_predictions
                                   WHERE context=? AND action=?""", key).fetchone()
        self.pending = key, prior
        self.db.executemany("""INSERT INTO play_exposure VALUES (?,?,1)
            ON CONFLICT(context,action) DO UPDATE SET visits=visits+1""",
                            ((key, action) for key in ('', self.context(item))))

    def observe(self, effect, nodes):
        key, prior = self.pending
        self.pending = None
        expected, fast, slow, trials, hits = prior or ('null', .5, .5, 0, 0)
        correct = None
        if prior:
            correct = json.loads(expected) == effect
            error = float(not correct)
            fast += .5 * (error - fast)
            slow += .1 * (error - slow)
            trials += 1
            hits += int(correct)
        with self.db:
            self.db.execute('INSERT OR REPLACE INTO play_predictions VALUES (?,?,?,?,?,?,?)',
                            (*key, json.dumps(effect), fast, slow, trials, hits))
            self.db.execute('INSERT INTO play_frames(nodes,action) VALUES (?,?)', (json.dumps(nodes),key[1]))
            self.db.execute('DELETE FROM play_frames WHERE id <= (SELECT max(id)-64 FROM play_frames)')
        return dict(expected=json.loads(expected), correct=correct, trials=trials, hits=hits,
                    progress=round(self.progress(fast, slow, trials), 5))

    def replay(self, memory):
        """Reserve one proposal for a recurring pair above chance co-occurrence."""
        singles, pairs = Counter(), Counter()
        frames = self.db.execute('SELECT nodes FROM play_frames ORDER BY id').fetchall()
        for row, in frames:
            nodes = sorted(set(json.loads(row)))
            singles.update(nodes)
            pairs.update(combinations(nodes, 2))
        # Rank by excess joint observations. Avoid promoting ubiquitous signals.
        scores = Counter()
        for (left, right), n in pairs.items():
            excess = n * len(frames) - singles[left] * singles[right]
            if n >= 2 and excess > 0:
                scores[left, right] = excess
        with self.db:
            for pair, _ in scores.most_common(32):
                if memory.propose(pair):
                    return 1
        return 0


class Student:
    def __init__(self, db, variant='reference', *, discover=False, mixture='off'):
        self.configuration = dict(variant=variant, discover=discover, mixture=mixture)
        self.events = []

        async def publish(event):
            self.events.append(event)

        self.engine = LiveEngine(db, Associations(db), publish, cooldown=0, allow_external=False,
                                 background_credit=False, clock=lambda: self.stamp, mixture=mixture)
        self.engine.defer_sensory_checkpoint = True
        self.db = db
        self.active = []
        self.database_bytes = stats(self.engine)['bytes']
        self.engine.sensory.elastic = True
        controller = 'delayed' if variant == 'delayed-relational' else variant
        if variant == 'delayed-relational':
            variant = 'relational'
        if variant not in ('reference','context','elapsed','adaptive','delayed','recall','prospective','intent','masked','relational','withheld'):
            raise ValueError('Invalid variant')
        self.direction = (Direction(db, controller in ('adaptive','delayed'), controller=='delayed', controller=='elapsed')
                          if controller in ('context','elapsed','adaptive','delayed') else None)
        self.episodic = EpisodicMemory(db) if variant in ('recall','prospective','intent','masked','relational','withheld') else None
        self.prospective = variant in ('prospective','intent','masked','relational','withheld')
        self.intention = variant in ('intent','masked')
        self.mask_route = variant in ('masked','withheld')
        self.prerequisites = Prerequisites(db, discover=discover) if variant in ('relational','withheld') else None
        self.episode_previous = {}
        self.body = None
        self.body_mode = 'off'
        self.explorer = Exploration(db,self.direction)
        self.explorer.delayed = DelayedRecall(db)
        self.engine.decisions.exploration['playground'] = self.explorer
        db.execute('CREATE TABLE IF NOT EXISTS play_effects (effect TEXT PRIMARY KEY, encounters INTEGER NOT NULL)')
        db.execute('CREATE TABLE IF NOT EXISTS resident_state (id INTEGER PRIMARY KEY, rng TEXT, cursor INTEGER)')
        saved = db.execute('SELECT rng,cursor FROM resident_state WHERE id=1').fetchone()
        if saved:
            version, internal, gaussian = json.loads(saved[0])
            self.engine.decisions.rng.setstate((version, tuple(internal), gaussian))
            self.engine.pathways.cursor = saved[1]
        self.last = None
        self.open_task = None
        self.start = db.execute('SELECT coalesce(max(id),0) FROM live_decisions').fetchone()[0]
        # A playground episode may span several checkpoints and unrelated
        # streams. Keep the last issued forecasts and parent pointer together.
        db.execute('CREATE TABLE IF NOT EXISTS resident_focus (id INTEGER PRIMARY KEY, body TEXT)')
        saved = db.execute('SELECT body FROM resident_focus WHERE id=1').fetchone()
        if saved:
            focus = json.loads(saved[0])
            if focus['episode'] and self.episodic:
                self.episode_previous['playground'] = focus['episode']
            prior = focus['frame']
            if prior:
                prior['transforms'] = [(channel, op, freeze(left), freeze(right), value, gain)
                                       for channel, op, left, right, value, gain in prior['transforms']]
                prior['sensors'] = tuple(prior['sensors'])
                self.engine.pathways.recent['playground'] = prior
                self.open_task = focus['task']
                if self.open_task is not None:
                    self.start = min(self.start, self.open_task - 1)

    def set_research(self, mode):
        if mode not in ('active','shadow','off'):
            raise ValueError('Unknown research mode')
        if mode != 'off' and self.explorer.research is None:
            self.explorer.research = Research(self.db, mode)
        if self.explorer.research:
            self.explorer.research.mode = mode
            if mode == 'off':
                self.explorer.research.central['gap'] = True
                self.explorer.research.save()
                self.explorer.research = None
        elif not getattr(self, 'checked_gap', False):
            # A period with research disabled can cross a checkpoint.
            self.checked_gap = True
            if self.db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='research_memory'").fetchone():
                self.db.execute("UPDATE research_memory SET body=json_set(body,'$.gap',1) WHERE role='central'")

    def save_focus(self):
        prior = self.engine.pathways.recent.get('playground')
        # Exclude transient Firing objects, text proposals and routing scratch.
        fields = ('nodes', 'guesses', 'baseline', 'resources', 'memory', 'forecast', 'score',
                  'sensors', 'domain', 'action', 'expected_effect', 'strategy', 'goal', 'decision',
                  'transforms', 'routes', 'bound_actions')
        frame = {k: prior[k] for k in fields if k in prior} if prior else None
        focus = dict(frame=frame, task=self.open_task, episode=self.episode_previous.get('playground'))
        self.db.execute('INSERT OR REPLACE INTO resident_focus VALUES (1,?)', (json.dumps(focus),))

    async def decide(self, inputs, stamp):
        self.stamp = stamp
        self.explorer.delayed.senses = self.explorer.senses
        original = inputs
        self.explorer.body = None
        if self.body_mode != 'off' and embodied(inputs) and not inputs.get('goal'):
            if self.body is None:
                self.body = BodyMemory(self.db)
            self.explorer.body = self.body
            self.body.begin(inputs, self.body_mode)
        elif embodied(inputs):
            # A later return to this controller must not complete a horizon
            # across an interval it did not observe, including a restart.
            if self.body:
                self.body.d['mode'] = 'off'
            elif not getattr(self,'body_gap',False):
                self.body_gap = True
                if self.db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='body_memory'").fetchone():
                    self.db.execute("UPDATE body_memory SET body=json_set(body,'$.mode','off') WHERE id=1")
        if self.explorer.research and inputs.get('stream') == 'playground':
            self.explorer.research.begin(inputs)
        recalled = []
        trace = None
        self.explorer.inferred = set()
        self.explorer.completion_proposal = None
        self.explorer.opportunity = None
        if self.episodic and inputs.get('symbols'):
            recalled = self.episodic.recall(inputs['symbols'], limit=4)
            additions = []
            route_features = []
            if self.prospective:
                routes = []
                if self.prerequisites:
                    self.prerequisites.senses = self.explorer.senses
                    proposal = self.prerequisites.predict(inputs, stamp[0])
                    if self.prerequisites.discover and not inputs.get('goal') and inputs.get('stream') == 'playground':
                        self.explorer.opportunity = self.prerequisites.opportunity(inputs)
                    if proposal:
                        proposal['masked'] = self.mask_route
                        self.explorer.completion_proposal = proposal
                        trace = dict(proposal, first=proposal['actions'][0], continued=False,
                                     length=len(proposal['actions']))
                else:
                    routes = self.episodic.routes(inputs)
                if self.intention:
                    trace = self.episodic.commitment(inputs, routes)
                    routes = [] if self.mask_route else routes[:1]
                for route in routes:
                    for step, action in enumerate(route["actions"]):
                        route_features.append(f"possible-step/{step}/{action}")
                for action, target, support in self.episodic.predict(inputs):
                    additions.append(f'anticipated/{action}/{target}/{support}')
            for row in recalled:
                additions.extend('remembered/' + symbol for symbol in row['symbols'][:12])
                if row['sensors']:
                    readings = row['sensors']
                    if self.explorer.senses != 'off':
                        # Keep a compact copy of every physical reading in a
                        # recalled episode, including changing internal ones.
                        additions.extend(f'remembered-level/{i}/{min(15,int(value*16))}'
                                         for i,value in enumerate(readings[:8]))
                    else:
                        additions.extend('remembered-sensor/' + str(i) + '/' + str(value)
                                         for i, value in enumerate(readings[:3]))
                for transition in row['transitions']:
                    additions.extend('previous-transition/' + transition['action'] + '/' + symbol
                                     for symbol in transition['symbols'][:4])
            additions = [value for value in dict.fromkeys(additions) if len(value) <= 100]
            room = 256 - len(inputs['symbols'])
            cues = additions[:min(48, room)]
            cues.extend(route_features[:room-len(cues)])
            self.explorer.inferred = set(cues).difference(inputs['symbols'])
            # A typed offer menu has exactly one record per attribute and
            # option. Recalled symbols must never masquerade as new readings.
            if inputs.get('stream') != 'offers' or self.engine.decisions.offers.mode == 'off':
                inputs = dict(inputs, symbols=list(inputs['symbols']) + cues)
        self.engine.sensory.can_expand = self.database_bytes < MAX_MEMORY * .75
        experts = self.engine.pathways.experts
        if experts:
            experts.can_expand = self.engine.sensory.can_expand
        self.events.clear()
        item = await self.engine.submit(**inputs)
        await self.engine.queue.join()
        if any(e['type'] == 'processing_error' for e in self.events):
            failure = self.engine.failed_observation
            self.engine.failed_observation = None
            if failure and failure[0] == item['id']:
                raise failure[1]
            raise RuntimeError('Observation failed')
        d = next(e for e in self.events if e['type'] == 'live_decision')
        if self.episodic:
            self.episodic.record(d['decision_id'], original, stamp[0])
            stream = original.get('stream')
            previous = self.episode_previous.get(stream)
            if previous and not original.get('reset_context'):
                self.episodic.link(previous[0], previous[1], d['decision_id'])
            self.episode_previous[stream] = (d['decision_id'], d['action'])
        self.last = (item['stream'], d['decision_id'])
        treatment = self.engine.pathways.recent[item['stream']]
        active = list(dict.fromkeys([s.removeprefix('sense/') for s in treatment['nodes']] +
                     [s for e in self.events if e['type'] == 'sensory_learning' for s in e['active']]))
        reply = next((e for e in self.events if e['type'] == 'output'), {})
        evidence = d.get('proposal') or (reply.get('evidence') or [{}])[0]
        votes = {k: round(v['score'], 4) for k, v in d['alternatives'].items()}
        result = dict(id=d['decision_id'], action=d['action'], reason=d['decision'], votes=votes,
                    score=reply.get('score'), strategy=d['strategy'], timing=d['timing'],
                    rule=evidence.get('rule') if isinstance(evidence, dict) else None,
                    active=active[:100], resources=d['resources'], memory=len(d['memory']['ages']),
                    skill=d['skill'], count=stats(self.engine))
        if item['stream'] == 'playground' and self.explorer.delayed.mode != 'off':
            result['study'] = self.explorer.delayed.study.report
            if self.explorer.delayed.preview is not None:
                result['reading_forecasts'] = self.explorer.delayed.preview
        if d.get('research'):
            result.update(research=d['research'], purpose=d['purpose'])
        if d.get('deliberation'):
            result['deliberation'] = d['deliberation']
        if d.get('intention'):
            result['intention'] = d['intention']
        if experts:
            sample = {}
            fired = []
            for head, forecast in d['mixture']['forecasts'].items():
                consulted = forecast['specialists']
                fired.extend('expert/' + str(r['id']) for r in consulted)
                sample[head] = dict(base=forecast['baseline'], combined=forecast['combined'],
                                    votes=[[r['id'], r['influence']] for r in consulted])
            result['mixture'] = sample
            result['routing_trial'] = d['routing_trial']
            result['signal_forecasts'] = d['signal_forecasts'][:32]
            fired.extend('expert/'+str(f[0]) for f in result['signal_forecasts'] if f[3])
            belief = d['belief']
            inquiry = d.get('investigation') or {}
            futures = d.get('futures', {})
            # Use menu indices instead of relaying another set of strings.
            # Preserve the worker's menu order for the supervisor.
            options = list(votes)
            answer = inquiry.get('answer')
            if inquiry.get('question') or answer:
                result['inquiry'] = dict(
                    cue=inquiry.get('question'), probability=inquiry.get('positive'),
                    blind=inquiry['blind_return'], informed=inquiry['informed_return'],
                    answer=None if not answer else dict(
                        origin=answer.get('origin'), observed=answer['observed'],
                        before=options.index(answer['before']), after=options.index(answer['after']),
                        baseline=answer['baseline'], estimate=answer['informed'],
                        share=answer['share'], adjustment=answer['adjustment']))
            best = sorted(options, key=lambda a: (a == d['action'],votes[a]), reverse=True)[:5]
            branches = [[options.index(a), round(futures[a]['return_estimate'],6),
                         round(futures[a]['voi'],6),round(futures[a]['change'],6),
                         round(futures[a]['uncertainty'],6)] for a in best if a in futures]
            result['reasoning'] = dict(
                state=belief['state'], entropy=belief['entropy'], unknown=belief['unknown'],
                surprised=belief['surprised'], accounts=len(belief['posterior']),
                leaders=sorted(belief['posterior'].items(), key=lambda pair: -pair[1])[:4],
                horizon=d['effort']['horizon'], budget=d['effort']['budget'],
                disagreement=inquiry.get('disagreement'), information=inquiry.get('information'),
                change=inquiry.get('changed'), expected=inquiry.get('simulated'),
                alternative=inquiry.get('simple'),
                changed=(inquiry.get('answer') or {}).get('changed'),
                alternatives=branches, weights=d['effort']['weights'],
                associations=len(d.get('associations', ())))
            result['active'] = list(dict.fromkeys(fired + active))[:100]
        if (self.direction and item['stream']=='playground' and self.explorer.pending
                and not (self.explorer.body and self.explorer.body.active)):
            candidates = self.direction.context.issued[d['action']]
            _, previous = self.explorer.pending
            result['anticipation'] = dict(
                known=bool(candidates or previous), clue=candidates[0][1] if candidates else None,
                expected=candidates[0][2] if candidates else json.loads(previous[0]) if previous else None)
        if self.explorer.opportunity:
            tip = self.explorer.opportunity
            result['opportunity'] = dict(tip, followed=tip['first']==d['action'])
        if self.episodic:
            result['recall'] = recalled
            if trace:
                if self.explorer.completion_proposal:
                    trace.update(self.explorer.completion_proposal)
                trace['masked'] = self.mask_route
                trace['followed'] = trace['first'] == d['action']
                # Full bindings and forecast sequences stay in the private
                # plan. Keep the public route receipt bounded.
                for key in ('effects','condition','relations','bindings','final_action','prerequisite'):
                    trace.pop(key, None)
                result['route'] = trace
        # Trim only optional display samples, never decisions or training data.
        for key in ('active','recall','signal_forecasts'):
            while result.get(key) and len(encoded(result)) > 32768:
                result[key] = result[key][:len(result[key])//2]
        self.active = result['active']
        return result

    async def rate(self, reward, done, success):
        await self.engine.feedback(*self.last, reward, terminal=done, success=success)
        while self.engine.decisions.episodes.pending():
            self.engine.decisions.episodes.resume()
        self.last = None

    async def experience(self, effect, task=False, success=None, consequence=None, after=None):
        """Separate free exploration from externally verified outcomes."""
        if not self.last or self.last[0] != 'playground':
            raise ValueError('Missing exploration decision')
        # Replay the observations available before choosing. The action and
        # its eventual outcome must never be arguments of a proposed pair.
        frame = self.engine.pathways.recent['playground']
        nodes = [f.name for f in frame['selected']][:24]
        nodes.extend([n for n in frame['nodes'] if n.startswith('pair/')][:8])
        forecast = self.explorer.observe(effect, nodes)
        action = frame['decision']['action']
        with self.db:
            # Make only the realized result available to the following
            # observation on this stream. No reward or evaluator metadata.
            if self.explorer.delayed.mode != 'off':
                self.explorer.delayed.study.settle(self.last[1], effect)
            frame['decision']['effects'] = self.engine.decisions.intentions.effect(self.last[1], effect)
        decision = self.last[1]
        agency = None
        with self.db:
            encounters, intrinsic_reward = encounter(self.db, effect)
        if task:
            self.open_task = self.open_task or self.last[1]
            reward = -.01 if success is None else (1. if success else -1.)
            await self.rate(reward, success is not None, success)
            if success is not None:
                self.open_task = None
        else:
            reward = intrinsic_reward
            if self.explorer.body is not None:
                agency = self.explorer.body.confirm(after, reward, effect)
            await self.engine.feedback(*self.last, reward, intrinsic=True)
        self.last = None
        if self.explorer.research:
            self.explorer.research.observe(effect, reward, success)
        reply = dict(reward=reward, encounters=encounters, forecast=forecast)
        if agency:
            reply['agency'] = agency
        if self.explorer.delayed.mode != 'off':
            with self.db:
                self.explorer.delayed.study.future.observe(decision, effect, reward, task and success is not None)
            reply['delayed'] = self.explorer.delayed.summary()
        if self.direction and not (self.explorer.body and self.explorer.body.active):
            reply['forecast'] = self.direction.feedback(action, effect, forecast, reward, task, success,
                                                          self.engine.decisions.episodes.discount,consequence)
            reply['controller'] = self.direction.summary()
        return reply

    def review(self):
        pathways = self.engine.pathways
        alternative = self.engine.decisions.world.dream()
        recurring = self.explorer.replay(pathways.memory)
        return dict(pairs=recurring + pathways.dream(limit=2-recurring),
                    recurring=recurring, alternative=bool(alternative))

    def persist(self):
        with self.db:
            if self.direction:
                self.direction.save()
            self.engine.sensory.checkpoint()
            self.engine.text_stream.save(self.db)
            self.explorer.delayed.save()
            if self.explorer.research:
                self.explorer.research.save()
            if self.body is not None:
                self.body.save(self.db)
            self.save_focus()
            self.db.execute('INSERT OR REPLACE INTO resident_state VALUES (1,?,?)',
                            (json.dumps(self.engine.decisions.rng.getstate()), self.engine.pathways.cursor))
            # Only completed trajectories are compacted. The supervisor keeps
            # the independent action journal outside this database.
            end = self.open_task-1 if self.open_task else self.db.execute(
                'SELECT coalesce(max(id),0) FROM live_decisions').fetchone()[0]
            # Preserve the exact offered comparison until an outstanding
            # external rating has been applied, including across checkpoints.
            self.db.execute('''UPDATE live_decisions SET evidence=json_object(
                'world',json_extract(evidence,'$.world'),'resources',json_extract(evidence,'$.resources'))
                WHERE id>? AND id<=? AND NOT (stream='offers' AND reward IS NULL)''', (self.start, end))
            self.start = end
            self.db.execute('DELETE FROM live_events WHERE id < (SELECT max(id)-256 FROM live_events)')
            retire_receipts(self.db, open_task=self.open_task)
            if self.engine.pathways.experts:
                self.engine.pathways.experts.returns.retire()
        self.compact()

    def snapshot(self, sink=None):
        self.persist()
        if sink is not None:
            self.database_bytes = stats(self.engine)['bytes']
            send_database(self.db, sink)
            return
        image = self.db.serialize()
        self.database_bytes = len(image)
        return image

    def compact(self):
        """Repack fragmented pages under memory pressure, preserving learned rows."""
        pages = self.db.execute('PRAGMA page_count').fetchone()[0]
        size = self.db.execute('PRAGMA page_size').fetchone()[0]
        if pages * size < min(96 * 1024**2, MAX_MEMORY * .75):
            return False
        # Large decision receipts shrink after credit. Include slack inside
        # used pages to avoid paying for a rebuild when little can be saved.
        free = self.db.execute('PRAGMA freelist_count').fetchone()[0] * size
        if self.db.execute("SELECT sqlite_compileoption_used('ENABLE_DBSTAT_VTAB')").fetchone()[0]:
            free += self.db.execute('SELECT coalesce(sum(unused),0) FROM dbstat').fetchone()[0]
        if free < pages * size / 4:
            return False
        self.db.execute('VACUUM')
        return True


def configure_database(db):
    db.executescript('PRAGMA temp_store=MEMORY; PRAGMA trusted_schema=OFF;')
    # The page size comes from the restored SQLite image.
    page_size = db.execute('PRAGMA page_size').fetchone()[0]
    pages = MAX_MEMORY // page_size
    actual = db.execute(f'PRAGMA max_page_count={pages}').fetchone()[0]
    if actual != pages:
        raise RuntimeError('Could not enforce database size limit')


async def run():
    source, sink = sys.stdin.buffer, sys.stdout.buffer
    db = sqlite3.connect(':memory:')
    db.execute('SELECT randomblob(8)').fetchone()
    if sys.argv[1:] == ['index']:
        from .promotion import index_memory
    confine()
    send(sink, b'ready')
    if '--blank' in sys.argv[2:]:
        receive(source, 0)
    else:
        load_database(db, source)
    configure_database(db)
    if sys.argv[1:] == ['index']:
        return index_memory(db, source, sink)
    seed = json.loads(receive(source,131072)) if '--offer-seed' in sys.argv[2:] else None
    mixture = next((v.split('=',1)[1] for v in sys.argv[2:] if v.startswith('--mixture=')), 'off')
    student = Student(db, sys.argv[1] if len(sys.argv)>1 else 'reference',
                      discover='--discover' in sys.argv[2:], mixture=mixture)
    engine = student.engine
    experts = engine.pathways.experts
    await engine.start()
    initial = stats(engine)
    if seed is not None:
        # Never reset what this lifetime has learned on a subsequent restart.
        with db:
            initial['offer_status'] = engine.decisions.offers.seed_once(seed)
    send(sink, encoded(initial))
    while True:
        msg = json.loads(receive(source, PACKET_BYTES + 1024 if experts else 8192))
        match msg['op']:
            case 'observe':
                memory = student.explorer.delayed
                senses = msg.get('senses', 'off')
                if senses not in ('off','shadow','active'):
                    raise ValueError('Invalid sensing mode')
                student.explorer.senses = senses
                student.body_mode = msg.get('body_mode', 'off')
                if student.body_mode not in ('active', 'shadow', 'off'):
                    raise ValueError('Invalid embodiment mode')
                student.set_research(msg.get('research', 'off'))
                mode = msg.get('recall_mode', 'off')
                if mode not in ('off', 'shadow', 'active'):
                    raise ValueError('Invalid recall mode')
                memory.mode = mode
                if mode == 'off' and msg['input'].get('stream') == 'playground':
                    # Do not join two nonconsecutive periods of experience.
                    memory.reset('playground')
                result = await student.decide(msg['input'], msg['stamp'])
            case 'experience':
                result = await student.experience(msg['effect'], msg.get('task',False), msg.get('success'),
                                                  msg.get('consequence'), msg.get('after'))
            case 'remember':
                if student.episodic is None:
                    raise ValueError('Episodic import requires the recall variant')
                record = msg['record']
                student.episodic.record(record['id'], record['observation'], record['stamp'])
                if record.get('previous'):
                    student.episodic.link(record['previous'][0], record['previous'][1], record['id'])
                result = True
            case 'rate':
                await student.rate(*msg['result'])
                result = True
            case 'review':
                result = student.review()
            case 'consolidate' if experts:
                created = experts.dream()
                result = dict(created=created)
                if msg.get('summary'):
                    result['summary'] = experts.status()
                    result['summary']['intentions'] = engine.decisions.intentions.summary()
                    result['summary']['windows'] = engine.pathways.adviser.summary()
            case 'specialists' if experts:
                result = dict(summary=experts.status(), latest=experts.events(),
                              records=experts.catalogue(msg.get('after', 0), limit=16))
            case 'explain' if experts:
                result = experts.explain(msg['ident'])
            case 'teach' if experts:
                result = experts.pack(msg.get('ident'), method=msg.get('method', 'both'),
                                      limit=msg.get('limit', 16))
            case 'learn' if experts:
                with db:
                    result = experts.attach(msg['packet'], msg.get('origin', 'external'))
            case 'specialist' if experts:
                with db:
                    result = experts.enable(msg['ident'], msg['enabled'])
            case 'graph':
                payload = projection(engine, msg.get('compact', False), student.active)
                send(sink, payload)
                continue
            case 'save':
                student.persist()
                research = student.explorer.research
                if research:
                    try:
                        await rehearse(student)
                    except (ArithmeticError, ValueError, RuntimeError, KeyError, sqlite3.Error,
                            IndexError, TypeError, AssertionError) as error:
                        # A simulated trajectory can be unsupported. Keep the
                        # real checkpoint intact and surface the failure.
                        state = research.central
                        state['failures'] = state.get('failures', 0)+1
                        state['last_failure'] = type(error).__name__
                    with db:
                        research.save()
                student.database_bytes = stats(engine)['bytes']
                send_database(db, sink)
                continue
            case 'exit':
                return
            case _:
                raise ValueError('Unknown command')
        send(sink, encoded(result))


if __name__ == '__main__':
    try:
        asyncio.run(run())
    except Exception as error:
        # Report code locations without asking the confined worker to open
        # source files for traceback formatting or disclosing learner data.
        trace = error.__traceback__
        frames = []
        while trace:
            code = trace.tb_frame.f_code
            frames.append([code.co_filename.rsplit('/', 1)[-1], trace.tb_lineno])
            trace = trace.tb_next
        send(sys.stdout.buffer, encoded(dict(worker_error=type(error).__name__, frames=frames[-8:])))
        sys.exit(1)
