"""Bounded live observation processing and independent output decisions."""
import asyncio
import json
import time
from .live_pathways import LivePathways
from .live_decisions import LiveDecisions
from .live_features import observations
from .dialogue import DialogueMemory
from .hierarchy import Hierarchy
from .text_stream import TextStream
from .sensory_lab import SensoryLab
import math
from .ollama_client import stream_chat, MODEL, URL

class LiveEngine:
    def __init__(self, db, associations, publish, threshold=0.25, margin=0.1, cooldown=3.0):
        self.db=db; self.associations=associations; self.publish=publish
        self.threshold=threshold; self.margin=margin; self.cooldown=cooldown
        self.queue=asyncio.Queue(maxsize=128); self.task=None; self.last_sent={}
        self.dialogue=DialogueMemory(db); self.previous_text={}
        self.hierarchy=Hierarchy(limit=1024, proposal_budget=256)
        self.text_stream=TextStream(); self.generation=None
        self.sensory=SensoryLab(db)
        self.pathways=LivePathways(db)
        self.decisions = LiveDecisions(db, self.pathways)
        self.processing = False
        db.execute('CREATE TABLE IF NOT EXISTS live_events (id INTEGER PRIMARY KEY, created_at TEXT DEFAULT CURRENT_TIMESTAMP, kind TEXT NOT NULL, payload TEXT NOT NULL)')
        db.commit()
    def record(self, kind, payload, *, commit=True):
        cursor=self.db.execute('INSERT INTO live_events(kind,payload) VALUES (?,?)',(kind,json.dumps(payload)))
        if commit: self.db.commit()
        return {'id':cursor.lastrowid,'type':kind,**payload}
    async def start(self):
        if not self.task or self.task.done(): self.task=asyncio.create_task(self.run())
    async def stop(self):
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
        self.pathways.recent.clear()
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
        event=self.record('observation',{'image':image,'text':text,'source':source,'events':events,'symbols':symbols,'outcome':outcome,'sensors':sensors,'stream':stream,
                                         'goal':goal,'actions':actions,'reset_context':reset_context})
        self.queue.put_nowait(event)
        return event
    async def run(self):
        while True:
            item=await self.queue.get()
            self.processing = True
            try: await self.process(item)
            except Exception as exc:
                await self.publish(self.record('processing_error',{'observation_id':item['id'],'detail':str(exc)}))
            finally:
                self.processing = False
                self.queue.task_done()
    async def feedback(self, stream, decision_id, reward):
        event, changed = self.decisions.feedback(stream, decision_id, reward, self.record)
        if changed:
            await self.publish(event)
        return event

    async def process(self,item):
        image=item['image']; text=item['text']
        stream = item['stream']
        if item.get('reset_context'):
            self.pathways.recent.pop(stream, None)
            self.previous_text.pop(stream, None)
            self.text_stream.previous.pop(stream, None)
            self.sensory.temporal.reset_stream(stream)
        activations = []
        occurrences = []
        if image is not None or text is not None or item.get('sensors') is not None:
            try:
                result=self.sensory.observe(image,text,item.get('sensors'),stream=item['stream'],checkpoint=False)
                with self.db:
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
            await self.publish(self.record('text_learning',{'observation_id':item['id'],**learning}))
            if URL and image is None and not item.get('actions'):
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
        firings = observations(item, activations, occurrences)
        pathway = self.pathways.observe(stream, firings, item.get('sensors') or (), text, context)
        forecast = pathway['forecast']
        if not item.get('actions') and forecast and pathway['margin'] >= self.margin:
            candidates.append(dict(text=forecast, score=pathway['score'], source='live_pathway',
                                   evidence=pathway['contributors']))
        working = self.pathways.recent[item['stream']]
        with self.db:
            routes, pathway['routing'] = self.pathways.memory.route(
                context, candidates, working.pop('previous_routes'), text)
            receipt, winner, decision_state = self.decisions.choose(
                item, working, candidates, self.threshold, self.margin, self.last_sent,
                self.cooldown, time.monotonic())
            decision = receipt['decision']
            if winner:
                effect_action = 'output/' + winner['text']
            elif decision == 'acted':
                effect_action = 'act/' + receipt['action']
            else:
                effect_action = 'decision/wait'
            transforms = self.pathways.attention.forecast(
                effect_action, working['sensors'], self.pathways.budget)
            receipt['sensor_forecasts'] = [
                dict(channel=channel, op=op, operands=[left, right], prediction=value, gain=gain)
                for channel, op, left, right, value, gain in transforms if gain > 0]
            chosen = self.record('live_decision', receipt, commit=False)
            output = None
            if winner:
                output = self.record('output', dict(observation_id=item['id'], decision_id=item['id'],
                                     stream=stream, text=winner['text'], word=winner['text'],
                                     score=winner['score'], evidence=winner['evidence'],
                                     source=winner['source']), commit=False)
        working.update(decision=decision_state, routes=routes, transforms=transforms)
        if winner:
            self.last_sent[winner['text']] = time.monotonic()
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
        modalities = {event['modality'] for event in item['events']}
        paired = not item.get('actions') and {'image', 'text'} <= modalities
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
