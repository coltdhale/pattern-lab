"""Bounded live observation processing and independent output decisions."""
import asyncio
import json
import time
from .live_pathways import LivePathways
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
    async def submit(self, image=None, text=None, source='rest', symbols=None, outcome=None, sensors=None, stream=None):
        stream = source if stream is None else stream
        if not isinstance(stream,str) or not 1 <= len(stream) <= 80: raise ValueError('stream must contain 1..80 characters')
        if image is None and text is None and symbols is None and sensors is None: raise ValueError('provide image, text, symbols, or sensors')
        if sensors is not None and (not 1 <= len(sensors) <= 64 or any(not math.isfinite(v) or not 0 <= v <= 1 for v in sensors)): raise ValueError('sensors require 1..64 normalized values')
        if (symbols is None) != (outcome is None): raise ValueError('symbols and binary outcome must be supplied together')
        if symbols is not None:
            if not 1 <= len(symbols) <= 256 or any(not isinstance(x,str) or not 1 <= len(x) <= 100 for x in symbols): raise ValueError('symbols require 1..256 strings of 1..100 characters')
            if outcome not in (0,1): raise ValueError('outcome must be binary')
            self.hierarchy.activate(symbols)
        events=self.associations.events(image,text) # validate before queuing
        if text is not None and len({e['value'] for e in events if e['modality']=='text'})>100: raise ValueError('at most 100 distinct words')
        if self.queue.full(): raise OverflowError('input queue is full')
        event=self.record('observation',{'image':image,'text':text,'source':source,'events':events,'symbols':symbols,'outcome':outcome,'sensors':sensors,'stream':stream})
        self.queue.put_nowait(event)
        return event
    async def run(self):
        while True:
            item=await self.queue.get()
            try: await self.process(item)
            except Exception as exc:
                await self.publish(self.record('processing_error',{'observation_id':item['id'],'detail':str(exc)}))
            finally: self.queue.task_done()
    async def process(self,item):
        image=item['image']; text=item['text']
        activations = []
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
            await self.publish(event)
        if text:
            learning=self.text_stream.observe(text,item['source'])
            await self.publish(self.record('text_learning',{'observation_id':item['id'],**learning}))
            if URL and image is None:
                if self.generation and not self.generation.done():
                    await self.publish(self.record('generation_skipped',{'observation_id':item['id'],'reason':'generation already running'}))
                else:
                    self.generation=asyncio.create_task(self.generate(item['id'],text))
        if item.get('symbols') is not None:
            symbols=item['symbols']; outcome=item['outcome']
            probability,model_id,fired=self.hierarchy.predict(symbols)
            activations = list(activations) + ['hierarchy/' + name for name in fired]
            self.hierarchy.learn(symbols,outcome)
            await self.publish(self.record('pattern_prediction',{'observation_id':item['id'],'probability':probability,'model_id':model_id,'fired':fired,'outcome':outcome,'patterns':len(self.hierarchy.definitions),'candidates':len(self.hierarchy.candidates)}))
        # Score against earlier observations, then learn from the current pair.
        prediction=self.associations.predict(image) if image is not None else {'predictions':[]}
        candidates=[{'text':c['word'],'score':c['score'],'evidence':c['evidence'],'source':'visual_association'} for c in prediction['predictions']]
        if text and image is None:
            candidates += [{**c,'source':'observed_text_transition'} for c in self.dialogue.candidates(text)]
        context = '+'.join(key for key in ('image','text','symbols','sensors') if item.get(key) is not None)
        pathway = self.pathways.observe(item['stream'], list(activations) + (item.get('symbols') or []),
                                        item.get('sensors') or (), text, context)
        forecast = pathway['forecast']
        if forecast and pathway['margin'] >= self.margin:
            candidates.append(dict(text=forecast, score=pathway['score'], source='live_pathway',
                                   evidence=pathway['contributors']))
        working = self.pathways.recent[item['stream']]
        with self.db:
            working['routes'] = self.pathways.memory.route(context, candidates,
                                                          working.pop('previous_routes'), text)
        # Different predictors can support the same action.
        by_text = {}
        for candidate in candidates:
            if candidate['score'] > by_text.get(candidate['text'], {}).get('score', -1):
                by_text[candidate['text']] = candidate
        candidates = list(by_text.values())
        candidates.sort(key=lambda c:c['score'],reverse=True)
        decision='no_candidate'
        if candidates:
            best=candidates[0]; second=candidates[1]['score'] if len(candidates)>1 else 0
            now=time.monotonic()
            if best['score']<self.threshold: decision='below_threshold'
            elif best['score']-second<self.margin: decision='ambiguous'
            elif now-self.last_sent.get(best['text'],-1e9)<self.cooldown: decision='cooldown'
            else:
                event=self.record('output',{'observation_id':item['id'],'text':best['text'],'word':best['text'],'score':best['score'],'evidence':best['evidence'],'source':best['source']})
                self.last_sent[best['text']]=now; decision='emitted'
                self.pathways.emitted(item['stream'], best['text'], best['source'])
                await self.publish(event)
        # Only successive text-only observations from the same source are linked.
        if text and image is None:
            previous=self.previous_text.get(item['source'])
            if previous: self.dialogue.observe_pair(previous,text)
            self.previous_text[item['source']]=text
        else:
            self.previous_text.pop(item['source'],None)
        if image is not None and text is not None:
            events=item['events']
            if any(e['modality']=='image' for e in events) and any(e['modality']=='text' for e in events):
                self.associations.train(image,text)
        pathway['expected_next_activation'] = working['expected_effect']
        pathway['decision'] = decision
        await self.publish(self.record('pathway_prediction', {'observation_id': item['id'], **pathway}))
        await self.publish(self.record('processed',{'observation_id':item['id'],'candidate_count':len(candidates),'decision':decision,'learned_pair':image is not None and text is not None and any(e['modality']=='image' for e in item['events']) and any(e['modality']=='text' for e in item['events'])}))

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
