"""Bounded live observation processing and independent output decisions."""
import asyncio
from itertools import chain
import json
import math
import time
from .live_pathways import LivePathways
from .live_decisions import LiveDecisions
from .live_arithmetic import complexity
from .live_features import Firing, observations
from .sequence_rules import SequenceRules
from .elapsed import ElapsedSense
from .dialogue import DialogueMemory
from .hierarchy import Hierarchy
from .text_stream import TextStream
from .sensory_lab import SensoryLab
from .ollama_client import stream_chat, MODEL, URL

class LiveEngine:
    defer_sensory_checkpoint = False
    def __init__(self, db, associations, publish, threshold=0.25, margin=0.1, cooldown=3.0,
                 *, background_credit=True, allow_external=True, sequence_rules=True, clock=None,
                 mixture='off'):
        self.db=db; self.associations=associations; self.publish=publish
        self.threshold=threshold; self.margin=margin; self.cooldown=cooldown
        self.queue=asyncio.Queue(maxsize=128); self.task=None; self.last_sent={}
        self.dialogue=DialogueMemory(db); self.previous_text={}
        self.hierarchy=Hierarchy(limit=1024, proposal_budget=256)
        self.text_stream=TextStream.load(db); self.generation=None
        self.saved_bytes = self.text_stream.bytes_seen
        self.sensory=SensoryLab(db)
        self.pathways=LivePathways(db, mixture=mixture)
        self.sequences = SequenceRules(db, self.pathways.budget) if sequence_rules else None
        self.decisions = LiveDecisions(db, self.pathways, self.sequences)
        self.elapsed = ElapsedSense(db, clock) if clock else None
        self.failed_observation = None
        self.processing = False
        self.background_credit = background_credit
        self.allow_external = allow_external
        self.credit_task = None
        db.execute('CREATE TABLE IF NOT EXISTS live_events (id INTEGER PRIMARY KEY, created_at TEXT DEFAULT CURRENT_TIMESTAMP, kind TEXT NOT NULL, payload TEXT NOT NULL)')
        db.commit()
    def record(self, kind, payload, *, commit=True):
        cursor=self.db.execute('INSERT INTO live_events(kind,payload) VALUES (?,?)',(kind,json.dumps(payload)))
        if commit: self.db.commit()
        return {'id':cursor.lastrowid,'type':kind,**payload}
    async def start(self):
        if not self.task or self.task.done(): self.task=asyncio.create_task(self.run())
        self._schedule_credit()

    def _schedule_credit(self):
        if (self.background_credit and self.task and not self.task.done()
                and (not self.credit_task or self.credit_task.done())
                and self.decisions.episodes.pending()):
            self.credit_task = asyncio.create_task(self._continue_credit())

    async def _continue_credit(self):
        # Give input, output and stop requests a turn between transactions,
        # including when the input queue never becomes empty.
        while True:
            await asyncio.sleep(0)
            try:
                with self.db:
                    page = self.decisions.episodes.resume()
                    if not page:
                        return
                    event = self.record('credit_progress', page, commit=False)
            except Exception as exc:
                # Rollback preserves the cursor for restart or the next rating.
                await self.publish(self.record('credit_error', dict(detail=str(exc))))
                return
            await self.publish(event)

    async def stop(self):
        if self.credit_task:
            self.credit_task.cancel()
            try:
                await self.credit_task
            except asyncio.CancelledError:
                pass
            self.credit_task = None
        if self.generation and not self.generation.done():
            self.generation.cancel()
            try: await self.generation
            except asyncio.CancelledError: pass
        self.generation=None
        if self.task:
            self.task.cancel()
            try: await self.task
            except asyncio.CancelledError: pass
            self.task=None
        while not self.queue.empty(): self.queue.get_nowait(); self.queue.task_done()
        self.previous_text.clear()
        if self.elapsed:
            self.elapsed.starts.clear()
        self.pathways.recent.clear()
        self.text_stream.previous.clear()
        if not self.defer_sensory_checkpoint:
            self.checkpoint_text()

    def checkpoint_text(self):
        if self.text_stream.bytes_seen != self.saved_bytes:
            with self.db:
                self.text_stream.save(self.db)
            self.saved_bytes = self.text_stream.bytes_seen
    async def submit(self, image=None, text=None, source='rest', symbols=None, outcome=None, sensors=None, stream=None,
                     *, goal=None, actions=None, reset_context=False):
        stream = source if stream is None else stream
        if not isinstance(stream,str) or not 1 <= len(stream) <= 80: raise ValueError('stream must contain 1..80 characters')
        if goal is not None and (not isinstance(goal, str) or not 1 <= len(goal) <= 100):
            raise ValueError('goal must contain 1..100 characters')
        if actions is not None:
            if (not isinstance(actions, list) or not 1 <= len(actions) <= self.decisions.world.budget
                    or any(not isinstance(a, str) or not a.strip() or len(a)>100 for a in actions)
                    or len(set(actions)) != len(actions)):
                raise ValueError('provide 1..32 distinct actions of 1..100 characters')
            actions = list(actions)
        if image is None and text is None and symbols is None and sensors is None: raise ValueError('provide image, text, symbols, or sensors')
        if sensors is not None and (not 1 <= len(sensors) <= 64 or any(not math.isfinite(v) or not 0 <= v <= 1 for v in sensors)): raise ValueError('sensors require 1..64 normalized values')
        if symbols is None and outcome is not None:
            raise ValueError('outcome requires symbols')
        if symbols is not None:
            if not 1 <= len(symbols) <= 256 or any(not isinstance(x,str) or not 1 <= len(x) <= 100 for x in symbols): raise ValueError('symbols require 1..256 strings of 1..100 characters')
            if outcome is None and not actions:
                raise ValueError('provide a binary outcome or available actions for symbols')
            if outcome is not None and outcome not in (0, 1):
                raise ValueError('outcome must be binary')
            self.hierarchy.activate(symbols)
        events=self.associations.events(image,text) # validate before queuing
        if text is not None and len({e['value'] for e in events if e['modality']=='text'})>100: raise ValueError('at most 100 distinct words')
        if self.queue.full(): raise OverflowError('input queue is full')
        stamp = {'stamp': self.elapsed.clock()} if self.elapsed else {}
        event=self.record('observation',{**stamp,'image':image,'text':text,'source':source,'events':events,'symbols':symbols,'outcome':outcome,'sensors':sensors,'stream':stream,
                                         'goal':goal,'actions':actions,'reset_context':reset_context})
        self.queue.put_nowait(event)
        return event
    async def run(self):
        while True:
            item=await self.queue.get()
            self.processing = True
            try: await self.process(item)
            except Exception as exc:
                # A resident handles one observation at a time. Retain the
                # exception in-process until the worker consumes this event.
                if self.defer_sensory_checkpoint:
                    self.failed_observation = (item['id'], exc)
                await self.publish(self.record('processing_error',{'observation_id':item['id'],'detail':str(exc)}))
            finally:
                self.processing = False
                self.queue.task_done()
    async def feedback(self, stream, decision_id, reward, terminal=None, success=None, *, intrinsic=False):
        event, changed = self.decisions.feedback(stream, decision_id, reward, self.record, terminal, success, intrinsic=intrinsic)
        try:
            if changed:
                if terminal:
                    working = self.pathways.recent.get(stream, {})
                    if working.get('decision', {}).get('id') == decision_id:
                        self.reset_stream(stream)
                await self.publish(event)
        finally:
            # The rating is committed even if a subscriber disconnects.
            # A retry may also wake unfinished work without repeating a vote.
            self._schedule_credit()
        return event

    def reset_stream(self, stream):
        if self.elapsed:
            self.elapsed.starts.pop(stream, None)
        self.pathways.recent.pop(stream, None)
        self.previous_text.pop(stream, None)
        self.text_stream.previous.pop(stream, None)
        self.sensory.temporal.reset_stream(stream)

    async def process(self,item):
        image=item['image']; text=item['text']
        stream = item['stream']
        prior = self.pathways.recent.get(stream, {})
        if item.get('reset_context'):
            self.reset_stream(stream)
        elif prior and item.get('goal') is None:
            item = dict(item, goal=prior.get('goal'))
        elif prior and item.get('goal') != prior.get('goal'):
            self.reset_stream(stream)
        activations = []
        occurrences = []
        if image is not None or text is not None or item.get('sensors') is not None:
            try:
                result=self.sensory.observe(image,text,item.get('sensors'),stream=item['stream'],checkpoint=False)
                with self.db:
                    if not self.defer_sensory_checkpoint:
                        self.sensory.checkpoint()
                    event=self.record('sensory_learning',{'observation_id':item['id'],**result},commit=False)
            except Exception:
                # A failed write must not leave a model in memory that was
                # never committed to the developmental journal.
                self.sensory=SensoryLab(self.db)
                raise
            activations = result['active']
            occurrences = result['occurrences']
            await self.publish(event)
        if text:
            learning=self.text_stream.observe(text,stream)
            if not self.defer_sensory_checkpoint and self.text_stream.bytes_seen - self.saved_bytes >= 4096:
                self.checkpoint_text()
            await self.publish(self.record('text_learning',{'observation_id':item['id'],**learning}))
            if self.allow_external and URL and image is None and not item.get('actions'):
                if self.generation and not self.generation.done():
                    await self.publish(self.record('generation_skipped',{'observation_id':item['id'],'reason':'generation already running'}))
                else:
                    self.generation=asyncio.create_task(self.generate(item['id'],text))
        if item.get('outcome') is not None:
            symbols=item['symbols']; outcome=item['outcome']
            probability,model_id,fired=self.hierarchy.predict(symbols)
            activations = list(activations) + ['hierarchy/' + name for name in fired]
            self.hierarchy.learn(symbols,outcome)
            await self.publish(self.record('pattern_prediction',{'observation_id':item['id'],'probability':probability,'model_id':model_id,'fired':fired,'outcome':outcome,'patterns':len(self.hierarchy.definitions),'candidates':len(self.hierarchy.candidates)}))
        # Score against earlier observations, then learn from the current pair.
        prediction=self.associations.predict(image) if image is not None and not item.get('actions') else {'predictions':[]}
        candidates = [dict(text=c['word'], score=c['score'], evidence=c['evidence'],
                           source='visual_association')
                      for c in prediction['predictions'][:self.pathways.budget]]
        if text and image is None and not item.get('actions'):
            candidates += [{**c,'source':'observed_text_transition'} for c in self.dialogue.candidates(text)]
        context = '+'.join(key for key in ('image','text','symbols','sensors') if item.get(key) is not None)
        if self.elapsed:
            with self.db:
                item = dict(item, timing=self.elapsed.observe(stream, item['stamp']))
        firings = observations(item, activations, occurrences)
        explorer = self.decisions.exploration.get(stream)
        if getattr(explorer,'direction',None) is not None:
            firings = chain(explorer.relations(item.get('symbols')), firings)
        # Rules can fire alongside primitive observations. A firing can be
        # combined, credited or ignored by the ordinary live pathways.
        sequence = text or item.get('symbols')
        proposals = self.sequences.predict(stream, sequence) if self.sequences and sequence else []
        confirmed = [p for p in proposals if p.hits > p.misses]
        if confirmed:
            firings = chain((Firing(f'roles/sequence/{p.rule}', 'sequence', (p.value,)) for p in confirmed
                             if p.value is not None), firings)
        previous_proposals = self.pathways.recent.get(stream, {}).get('sequence_proposals', ())
        item = dict(item, tick=self.decisions.next_tick())
        delayed = getattr(explorer, 'delayed', None)
        prospects = []
        if delayed and delayed.mode != 'off':
            if item.get('sensors') and item.get('actions'):
                changes, recalled = delayed.observe(item)
                if delayed.mode == 'active':
                    firings = chain(firings, changes)
                    prospects = recalled
            else:
                delayed.reset(stream)
                delayed = None
        pathway = self.pathways.observe(stream, firings, item.get('sensors') or (), text, context, item=item)
        forecast = pathway['forecast']
        if not item.get('actions') and forecast and pathway['margin'] >= self.margin:
            candidates.append(dict(text=forecast, score=pathway['score'], source='live_pathway',
                                   evidence=pathway['contributors']))
        if confirmed and image is None and not item.get('actions'):
            # A familiar frame with an unresolved variable is evidence against
            # blindly repeating another observation's continuation.
            trust = max(p.score for p in confirmed)
            for c in candidates:
                if c['source'] == 'live_pathway':
                    c['score'] *= 1 - trust
            candidates.extend(dict(text=p.value, score=p.score, source='sequence_rule',
                                   evidence=[p.evidence()]) for p in confirmed if p.value is not None)
        working = self.pathways.recent[item['stream']]
        # A prospective association can retrieve evidence but cannot stand
        # in for a sensory observation or answer an outstanding question.
        working['prospects'] = prospects
        working['sequence_proposals'] = proposals
        working['bound_actions'] = tuple(item.get('actions') or ())
        working['goal'] = item.get('goal')
        modalities = {event['modality'] for event in item['events']}
        paired = not item.get('actions') and {'image', 'text'} <= modalities
        with self.db:
            routes, pathway['routing'] = self.pathways.memory.route(
                context, candidates, working.pop('previous_routes'), text)
            now = item['timing']['active'] if self.elapsed else time.monotonic()
            receipt, winner, decision_state = self.decisions.choose(
                item, working, candidates, self.threshold, self.margin, self.last_sent,
                self.cooldown, now)
            if delayed and delayed.mode != 'off':
                delayed.issue(item, receipt['action'])
            if self.elapsed:
                receipt['timing'] = item['timing']
            if paired:
                # A visual association predicts a word paired with this image.
                # Score after choosing, then retire it before the next label.
                labels = {event['value'] for event in item['events'] if event['modality'] == 'text'}
                visual = [r for r in routes if r['source'] == 'visual_association']
                routes = [r for r in routes if r['source'] != 'visual_association']
                pathway['routing']['paired_outcomes'] = self.pathways.memory.score_routes(visual, labels)
            decision = receipt['decision']
            if winner:
                effect_action = 'output/' + winner['text']
            elif decision == 'acted':
                effect_action = 'act/' + receipt['action']
            else:
                effect_action = 'decision/wait'
            resources = working['resources']
            transforms = self.pathways.attention.forecast(
                effect_action, working['sensors'], resources['arithmetic'], resources['retention'])
            receipt['sensor_forecasts'] = [
                dict(channel=channel, op=op, operands=[left, right], prediction=value, gain=gain,
                     operations=complexity((op, left, right)))
                for channel, op, left, right, value, gain in transforms if gain > 0 and 0 <= value <= 1]
            chosen = self.record('live_decision', receipt, commit=False)
            if self.sequences and sequence and image is None and not item.get('actions'):
                previous = self.previous_text.get(stream)
                if previous and text:
                    self.sequences.learn(stream, previous, text.strip(), previous_proposals)
                self.sequences.remember(stream, item['id'], sequence)
            output = None
            if winner:
                output = self.record('output', dict(observation_id=item['id'], decision_id=item['id'],
                                     stream=stream, text=winner['text'], word=winner['text'],
                                     score=winner['score'], evidence=winner['evidence'],
                                     source=winner['source']), commit=False)
        working.update(decision=decision_state, routes=routes, transforms=transforms)
        if winner:
            self.last_sent[winner['text']] = now
        if winner or decision == 'acted':
            self.pathways.acted(stream, effect_action, receipt['strategy'])
            if receipt['skill']:
                working['nodes'].append(f"skill/{receipt['skill']}")
        await self.publish(chosen)
        if output:
            await self.publish(output)
        if text and image is None and not item.get('actions'):
            previous=self.previous_text.get(stream)
            if previous: self.dialogue.observe_pair(previous,text)
            self.previous_text[stream]=text
        else:
            self.previous_text.pop(stream,None)
        if paired:
            self.associations.train(image, text)
        pathway['expected_next_activation'] = working['expected_effect']
        pathway['decision'] = decision
        await self.publish(self.record('pathway_prediction', {'observation_id': item['id'], **pathway}))
        await self.publish(self.record('processed', dict(
            observation_id=item['id'], candidate_count=len(item.get('actions') or candidates),
            decision=decision, learned_pair=paired)))

    async def generate(self, observation_id, text):
        async def emit(chunk):
            await self.publish(self.record('model_chunk',{'observation_id':observation_id,'model':MODEL,'text':chunk}))
        try:
            result=await stream_chat(text,emit)
            await self.publish(self.record('model_output',{'observation_id':observation_id,'model':MODEL,'text':result}))
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            await self.publish(self.record('model_error',{'observation_id':observation_id,'detail':str(exc)}))
