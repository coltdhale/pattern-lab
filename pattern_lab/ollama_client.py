"""Stream Ollama NDJSON without blocking the event loop."""
import asyncio
import json
import os
import urllib.request

URL = os.getenv('PATTERN_LAB_OLLAMA_URL', '')
MODEL = os.getenv('PATTERN_LAB_OLLAMA_MODEL', 'qwen2.5:0.5b')

async def stream_chat(text, emit):
    if not URL:
        raise RuntimeError('Ollama gateway is not configured')
    loop = asyncio.get_running_loop()
    queue = asyncio.Queue(maxsize=32)
    def produce():
        try:
            body = json.dumps({'model':MODEL, 'messages':[{'role':'user','content':text}], 'stream':True, 'options':{'num_predict':128,'num_ctx':2048}}).encode()
            req = urllib.request.Request(URL.rstrip('/')+'/api/chat', data=body, headers={'Content-Type':'application/json'})
            with urllib.request.urlopen(req, timeout=90) as response:
                for line in response:
                    event = json.loads(line)
                    if event.get('error'): raise RuntimeError(event['error'])
                    content = event.get('message', {}).get('content', '')
                    if content: asyncio.run_coroutine_threadsafe(queue.put(('chunk',content)),loop).result(timeout=90)
            asyncio.run_coroutine_threadsafe(queue.put(('end','')),loop).result(timeout=90)
        except Exception as exc:
            asyncio.run_coroutine_threadsafe(queue.put(('error',str(exc))),loop).result(timeout=90)
    worker = asyncio.create_task(asyncio.to_thread(produce))
    pieces=[]
    try:
        while True:
            kind, value = await queue.get()
            if kind == 'end': break
            if kind == 'error': raise RuntimeError(value)
            pieces.append(value)
            await emit(value)
        await worker
        return ''.join(pieces)
    finally:
        # Closing the loop or stopping a generation can leave a bounded thread
        # until the upstream request times out; the service allows one at a time.
        if not worker.done(): worker.cancel()
