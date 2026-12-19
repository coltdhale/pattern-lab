import json
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from .core import Learner
from .models import ModelChain
from .store import connect
learner=Learner(); chain=ModelChain(); db=connect(); state={'running':False,'started_at':None}; listeners=set()
class Input(BaseModel):
    image: str | list[list[int]]

async def broadcast(event):
    for ws in tuple(listeners):
        try: await ws.send_json(event)
        except Exception: listeners.discard(ws)
@asynccontextmanager
async def lifespan(app):
    yield; db.close()
app=FastAPI(title='Pattern Lab',version='0.2.0',lifespan=lifespan)
@app.get('/',response_class=HTMLResponse)
async def panel(): return Path(__file__).with_name('panel.html').read_text()
@app.get('/api/status')
async def status(): return {**state,'patterns':len(learner.rules),'inputs':db.execute('SELECT count(*) FROM inputs').fetchone()[0],'models':[{'model_id':m.model_id,'label':m.label} for m in chain.models], 'composites':learner.rules}
@app.get('/api/models')
async def models(): return {'models':[{'model_id':m.model_id,'label':m.label} for m in chain.models], 'composites':learner.rules, 'description':'Each node receives the previous node output; non-firing nodes pass input through.'}
@app.post('/api/start')
async def start():
    state.update(running=True,started_at=datetime.now(timezone.utc).isoformat()); await broadcast({'type':'status',**state}); return state
@app.post('/api/stop')
async def stop():
    state.update(running=False); await broadcast({'type':'status',**state}); return state
@app.post('/api/restart')
async def restart():
    learner.rules.clear(); learner.events.clear(); learner.next_id=1
    state.update(running=True,started_at=datetime.now(timezone.utc).isoformat()); await broadcast({'type':'status',**state}); return state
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
            try: await ws.send_json(await accept(Input.model_validate_json(data).image,'websocket'))
            except Exception as exc: await ws.send_json({'type':'error','detail':str(exc)})
    except WebSocketDisconnect: listeners.discard(ws)
@app.get('/api/history')
async def history(limit:int=100):
    if not 1<=limit<=500: raise HTTPException(400,'limit must be 1..500')
    return [dict(r) for r in db.execute('SELECT * FROM inputs ORDER BY id DESC LIMIT ?', (limit,)).fetchall()]
