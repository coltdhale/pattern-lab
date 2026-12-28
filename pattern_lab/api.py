import asyncio
import json
import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from .core import Learner
from .associations import Associations
from .models import ModelChain
from .live import LiveEngine
from .store import connect, DB_PATH
from .room_lab import RoomLab
from .arena import router as arena_router
from .grounded_session import GroundedSessions
from typing import Literal
learner=Learner(); chain=ModelChain(); db=connect(); associations=Associations(db); state={'running':False,'started_at':None}; listeners=set()
class Input(BaseModel):
    image: str | list[list[int]]

class LiveInput(BaseModel):
    image: str | list[list[int]] | None = None
    text: str | None = Field(default=None, max_length=2000)
    symbols: list[str] | None = Field(default=None, max_length=256)
    outcome: int | None = Field(default=None, ge=0, le=1)
    stream: str | None = Field(default=None, min_length=1, max_length=80)
    sensors: list[float] | None = Field(default=None, min_length=1, max_length=64)
    goal: str | None = Field(default=None, min_length=1, max_length=100)
    actions: list[str] | None = Field(default=None, min_length=1, max_length=32)
    reset_context: bool = False


class LiveFeedback(BaseModel):
    terminal: bool | None = Field(default=None, strict=True)
    success: bool | None = Field(default=None, strict=True)
    stream: str = Field(min_length=1, max_length=80)
    decision_id: int = Field(gt=0, le=9223372036854775807, strict=True)
    reward: float = Field(ge=-1, le=1, strict=True, allow_inf_nan=False)


class RoomRun(BaseModel):
    mode: Literal['choice', 'movement', 'hierarchy'] = 'choice'
    episodes: int = Field(default=10, ge=1, le=20)
    learn: bool = True
    reverse_controls: bool = False


class PairInput(BaseModel):
    image: str | list[list[int]]
    text: str = Field(min_length=1, max_length=2000)

async def broadcast(event):
    for ws in tuple(listeners):
        try: await ws.send_json(event)
        except Exception: listeners.discard(ws)
live=LiveEngine(db, associations, broadcast, mixture=os.getenv('KEV_MIXTURE', 'off'))
room_lab=RoomLab(DB_PATH)
@asynccontextmanager
async def lifespan(app):
    async def idle():
        while True:
            await asyncio.sleep(.25)
            if state['running']:
                emitted = grounded.deliver(live.record)
                if emitted:
                    await broadcast(emitted)
            if state['running'] and live.queue.empty() and not live.processing:
                if live.pathways.experts:
                    addition = live.pathways.experts.dream()
                    if addition:
                        await broadcast(live.record('specialist_discovered', addition))
                proposal = live.decisions.world.dream()
                if proposal:
                    await broadcast(live.record('live_counterfactual', proposal))
            if state['running'] and live.queue.empty() and not live.processing and live.pathways.replay:
                proposed = live.pathways.dream()
                if proposed:
                    await broadcast(live.record('pathway_replay', {'proposed': proposed}))
            if state['running'] and live.queue.empty() and asyncio.get_running_loop().time() - grounded_last_input >= 2:
                pending = grounded.pending()
                if pending:
                    session, original = pending
                    proposal = await asyncio.to_thread(grounded.propose, session, original, 'replay')
                    if state['running'] and live.queue.empty():
                        event = grounded.commit_proposal(session, original, proposal, live.record)
                        if event:
                            await broadcast(event)
    worker = asyncio.create_task(idle())
    try:
        yield
    finally:
        worker.cancel()
        try:
            await worker
        except asyncio.CancelledError:
            pass
    room_lab.cancel()
    await live.stop()
    db.close()
app=FastAPI(title='Pattern Lab',version='0.2.0',lifespan=lifespan)
app.include_router(arena_router)
@app.get('/',response_class=HTMLResponse)
async def panel(): return Path(__file__).with_name('panel.html').read_text()


def expert_pool():
    if not live.pathways.experts:
        raise HTTPException(409, 'Start the lab with KEV_MIXTURE=active or shadow')
    return live.pathways.experts


@app.get('/api/live/specialists')
async def specialists(after: int = 0, limit: int = 50):
    pool = expert_pool()
    if not 0 <= after < 2**63 or not 1 <= limit <= 128:
        raise HTTPException(422, 'Invalid catalogue window')
    return dict(summary=pool.status(), records=pool.catalogue(after, limit), activity=pool.events())


@app.get('/api/live/specialists/{ident}')
async def specialist(ident: int):
    try:
        return expert_pool().explain(ident)
    except (KeyError, OverflowError):
        raise HTTPException(404, 'Unknown specialist')


@app.post('/api/live/specialists/{ident}/{switch}')
async def specialist_switch(ident: int, switch: Literal['enable', 'offload']):
    try:
        with db:
            return expert_pool().enable(ident, switch == 'enable')
    except (KeyError, OverflowError):
        raise HTTPException(404, 'Unknown specialist')


@app.get('/api/live/beliefs/{ident}')
async def beliefs(ident: int):
    if not 1 <= ident < 2**63:
        raise HTTPException(422, 'Invalid situation ID')
    return expert_pool().beliefs.accounts(ident)

@app.post('/api/associations/train')
async def train_pair(payload: PairInput):
    if not state['running']: raise HTTPException(409, 'Lab is stopped')
    try: result = associations.train(payload.image, payload.text)
    except ValueError as exc: raise HTTPException(422, str(exc))
    await broadcast({'type': 'association_training', **result})
    return result

@app.post('/api/associations/predict')
async def predict_pair(payload: Input):
    try: return associations.predict(payload.image)
    except ValueError as exc: raise HTTPException(422, str(exc))

@app.post('/api/live', status_code=202)
async def live_input(payload: LiveInput):
    if not state['running']: raise HTTPException(409, 'Lab is stopped')
    try: return await live.submit(**payload.model_dump())
    except ValueError as exc: raise HTTPException(422, str(exc))
    except OverflowError as exc: raise HTTPException(429, str(exc))

@app.post('/api/live/feedback')
async def live_feedback(payload: LiveFeedback):
    if not state['running']:
        raise HTTPException(409, 'Lab is stopped')
    try:
        return await live.feedback(payload.stream, payload.decision_id, payload.reward,
                                   payload.terminal, payload.success)
    except KeyError as exc:
        raise HTTPException(404, exc.args[0]) from exc
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc


@app.get('/api/live/events')
async def live_history(after: int=0, limit: int=100):
    if after < 0 or not 1 <= limit <= 500: raise HTTPException(400, 'Invalid cursor or limit')
    rows=db.execute('SELECT id, kind, payload FROM live_events WHERE id>? ORDER BY id LIMIT ?', (after,limit)).fetchall()
    return [{'id':r['id'],'type':r['kind'],**json.loads(r['payload'])} for r in rows]

@app.get('/api/development')
async def development():
    sensory = live.sensory
    return {
        **sensory.status(),
        'patterns_definitions': [{'inputs': list(pair), 'id': name}
                                 for pair, name in sensory.lab.patterns.items()],
        'chunk_definitions': [{'inputs': list(pair), 'id': name}
                              for pair, name in sensory.byte_rules.items()],
        'temporal_definitions': sensory.temporal.definitions(),
        'archived_temporal_definitions': [{'id': name, **record} for name, record in sensory.temporal.archived.items()],
    }

@app.get('/api/room/{mode}')
def room_status(mode: Literal['choice', 'movement', 'hierarchy']):
    return room_lab.status(mode)

@app.post('/api/room/run')
def room_run(payload: RoomRun):
    if not state['running']:
        raise HTTPException(409, 'Lab is stopped')
    try:
        return room_lab.run(payload.mode, payload.episodes, learn=payload.learn,
                            reverse_controls=payload.reverse_controls,
                            continue_running=lambda: state['running'])
    except RuntimeError as exc:
        raise HTTPException(409, str(exc))

@app.get('/api/status')
async def status(): return {**state,'patterns':len(learner.rules),'inputs':db.execute('SELECT count(*) FROM inputs').fetchone()[0],'models':[{'model_id':m.model_id,'label':m.label} for m in chain.models], 'composites':learner.rules, 'development':live.sensory.status(), 'live_pathways':live.pathways.status(), 'decision_models': live.decisions.status(), 'sequence_learning': live.sequences.status(), 'live_hierarchy': {'patterns':len(live.hierarchy.definitions), 'candidates':len(live.hierarchy.candidates), 'stats':dict(live.hierarchy.stats)}}
@app.get('/api/models')
async def models(): return {'models':[{'model_id':m.model_id,'label':m.label} for m in chain.models], 'composites':learner.rules, 'description':'Primitive detectors evaluate the same image; composite discovery is experimental.'}
@app.post('/api/start')
async def start():
    state.update(running=True,started_at=datetime.now(timezone.utc).isoformat()); await live.start(); await broadcast({'type':'status',**state}); return state
@app.post('/api/stop')
async def stop():
    room_lab.cancel()
    state.update(running=False); await live.stop(); await broadcast({'type':'status',**state}); return state
@app.post('/api/restart')
async def restart():
    room_lab.cancel()
    await live.stop(); live.last_sent.clear()
    learner.rules.clear(); learner.events.clear(); learner.next_id=1
    state.update(running=True,started_at=datetime.now(timezone.utc).isoformat()); await live.start(); await broadcast({'type':'status',**state}); return state
async def accept(image,source):
    if not state['running']: raise HTTPException(409,'Lab is stopped; start it before submitting input')
    try: detected=chain.run(image)
    except ValueError as exc: raise HTTPException(422,str(exc))
    result=learner.observe(detected['firing_ids']); result.update(detected)
    raw=image if isinstance(image,str) else json.dumps(image)
    db.execute('INSERT INTO inputs(source,text,result) VALUES(?,?,?)',(source,raw,json.dumps(result))); db.commit()
    event={'type':'output','source':source,'input':raw,'result':result}; await broadcast(event); return event
@app.post('/api/input')
async def input_api(payload:Input): return await accept(payload.image,'rest')
@app.post('/api/input/{text}')
async def input_path(text:str):
    return await accept(text,'path')
@app.websocket('/ws')
async def websocket(ws:WebSocket):
    await ws.accept(); listeners.add(ws)
    try:
        while True:
            data=await ws.receive_text()
            try:
                payload=LiveInput.model_validate_json(data)
                if not state['running']: raise ValueError('Lab is stopped')
                event=await live.submit(source='websocket', **payload.model_dump())
                await ws.send_json({'type':'accepted','observation_id':event['id']})
            except Exception as exc: await ws.send_json({'type':'error','detail':str(exc)})
    except WebSocketDisconnect: listeners.discard(ws)
@app.get('/api/history')
async def history(limit:int=100):
    if not 1<=limit<=500: raise HTTPException(400,'limit must be 1..500')
    return [dict(r) for r in db.execute('SELECT * FROM inputs ORDER BY id DESC LIMIT ?', (limit,)).fetchall()]

# A dedicated experiment per session keeps the developmental room reproducible.

grounded = GroundedSessions(db)
grounded_last_input = 0.0


class GroundedInput(BaseModel):
    task: Literal['description', 'outcome'] = 'description'
    outcome: Literal[0, 1] | None = None
    session: str = Field(min_length=1, max_length=80)
    event_id: str = Field(min_length=1, max_length=100)
    image: str | None = Field(default=None, max_length=4160)
    text: str | None = Field(default=None, min_length=1, max_length=256)


@app.post('/api/grounded')
async def grounded_input(payload: GroundedInput):
    global grounded_last_input
    grounded_last_input = asyncio.get_running_loop().time()
    if not state['running']:
        raise HTTPException(409, 'Lab is stopped')
    try:
        decision, events = grounded.step(payload.session, payload.event_id, payload.image,
                                         payload.text, live.record, task=payload.task, outcome=payload.outcome)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    for event in events:
        await broadcast(event)
    return decision


@app.get('/api/grounded/{session}')
async def grounded_status(session: str):
    return grounded.status(session)


class GroundedFeedback(BaseModel):
    session: str = Field(min_length=1, max_length=80)
    event_id: str = Field(min_length=1, max_length=100)
    reward: Literal[-1, 1]


@app.post('/api/grounded/feedback')
async def grounded_feedback(payload: GroundedFeedback):
    if not state['running']:
        raise HTTPException(409, 'Lab is stopped')
    try:
        return grounded.feedback(payload.session, payload.event_id, payload.reward)
    except ValueError as exc:
        raise HTTPException(422, str(exc))


@app.post('/api/grounded/{session}/rollback/{revision}')
async def grounded_rollback(session: str, revision: int):
    try:
        return {'revision': grounded.rollback(session, revision)}
    except ValueError as exc:
        raise HTTPException(409, str(exc))
