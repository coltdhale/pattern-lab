"""Read-only resident feeds and an independent, ephemeral visual command stream."""
import gzip
import hmac
import json
import os
import queue
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

FILES = {'/neural-globe.html': ('neural-globe.html','text/html; charset=utf-8'),
         '/neural.js': ('neural.js','text/javascript; charset=utf-8'),
         '/studio.js': ('studio.js','text/javascript; charset=utf-8'),
         '/': ('index.html', 'text/html; charset=utf-8'),
         '/equations': ('equations.html','text/html; charset=utf-8'),
         '/equations/': ('equations.html','text/html; charset=utf-8'),
         '/equations.css': ('equations.css','text/css; charset=utf-8'),
         '/equations.js': ('equations.js','text/javascript; charset=utf-8'),
         '/equations/live.json': ('/equations/public.json','application/json'),
         '/returns/': ('returns.html','text/html; charset=utf-8'),
         '/returns.js': ('returns.js','text/javascript; charset=utf-8'),
         '/returns.json': ('returns.json','application/json'),
         '/play.js': ('play.js','text/javascript; charset=utf-8'),
         '/globe.js': ('globe.js','text/javascript; charset=utf-8'),
         '/app.js': ('app.js','text/javascript; charset=utf-8'),
         '/agents.js': ('agents.js','text/javascript; charset=utf-8'),
         '/agents.css': ('agents.css','text/css; charset=utf-8'),
         '/app.css': ('app.css','text/css; charset=utf-8'),
         '/live.json': ('/feed/live.json','application/json'),
         '/network.json': ('/feed/network.json','application/json')}


if not Path('/feed').is_dir():
    FILES['/'] = FILES['/neural-globe.html']

if Path('/farm').is_dir():
    FILES.update({'/farm/':FILES['/'],
                  '/farm/live.json':('/farm/live.json','application/json'),
                  '/farm/network.json':('/farm/network.json','application/json')})

if Path('/paused').is_dir() and Path('/paused-farm').is_dir():
    for prefix, folder in [('/paused/', '/paused/'), ('/paused/farm/', '/paused-farm/')]:
        FILES[prefix] = FILES['/']
        for name in ('live.json','network.json'):
            FILES[prefix+name] = (folder+name, 'application/json')


if Path('/shared').is_dir():
    FILES.update({'/shared/':('shared.html','text/html; charset=utf-8'),
                  '/shared.js':('shared.js','text/javascript; charset=utf-8'),
                  '/shared/live.json':('/shared/live.json','application/json')})


clients = set()
lock = threading.Lock()
api_key = os.environ.get('API_KEY', '').encode()
operations = {'fire', 'node', 'set', 'group', 'move', 'cluster', 'layer', 'remove', 'load'}


class Viewer(BaseHTTPRequestHandler):
    def do_POST(self):
        if urlsplit(self.path).path != '/api/commands':
            return self.send_error(404)
        host = self.headers.get('Host', '')
        origin = self.headers.get('Origin')
        if (host.split(':')[0] not in ('localhost', '127.0.0.1')
                or (origin and origin != 'http://' + host)
                or any(k.lower() in ('forwarded', 'via') or k.lower().startswith('x-forwarded-')
                       for k in self.headers)):
            return self.send_error(403)
        token = self.headers.get('X-API-Key') or self.headers.get('Authorization', '').removeprefix('Bearer ')
        if api_key and not hmac.compare_digest(token.encode(), api_key):
            return self.send_error(401)
        if self.headers.get_content_type() != 'application/json':
            return self.send_error(415)
        try:
            size = int(self.headers.get('Content-Length', 0))
            if not 0 < size <= 2097152:
                return self.send_error(413)
            msg = json.loads(self.rfile.read(size))
            ops = msg.get('ops') if isinstance(msg, dict) else None
            if not isinstance(ops, list) or not 0 < len(ops) <= 256 or not all(
                    isinstance(op, dict) and op.get('op') in operations for op in ops):
                return self.send_error(400)
            event = b'data: ' + json.dumps(msg, allow_nan=False, separators=(',', ':')).encode() + b'\n\n'
        except (ValueError, TypeError, RecursionError):
            return self.send_error(400)
        with lock:
            if any(channel.full() for channel in clients):
                return self.send_error(503)
            for channel in clients:
                channel.put_nowait(event)
            body = json.dumps({'viewers': len(clients)}).encode()
        self.send_response(202)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def events(self):
        channel = queue.Queue(maxsize=8)
        with lock:
            if len(clients) >= 12:
                return self.send_error(503)
            clients.add(channel)
        try:
            self.send_response(200)
            self.send_header('Content-Type', 'text/event-stream')
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Accel-Buffering', 'no')
            self.end_headers()
            self.wfile.write(b': ready\n\n')
            while True:
                try:
                    event = channel.get(timeout=10)
                except queue.Empty:
                    event = b': heartbeat\n\n'
                self.wfile.write(event)
        except (OSError, TimeoutError):
            pass
        finally:
            with lock:
                clients.discard(channel)

    def do_GET(self):
        if urlsplit(self.path).path == '/api/events':
            return self.events()
        target = FILES.get(urlsplit(self.path).path)
        if not target:
            self.send_error(404)
            return
        path, kind = target
        try:
            data = Path(path).read_bytes()
        except FileNotFoundError:
            self.send_error(503)
            return
        self.send_response(200)
        self.send_header('Content-Type', kind)
        if path.endswith('/live.json') or path == '/equations/public.json':
            self.send_header('X-Observer-Millis', str(time.time_ns() // 1_000_000))
        if kind == 'application/json' and len(data) >= 16384:
            self.send_header('Vary', 'Accept-Encoding')
            if 'gzip' in self.headers.get('Accept-Encoding','').replace(' ', '').split(','):
                data = gzip.compress(data, compresslevel=1)
                self.send_header('Content-Encoding','gzip')
        if '/farm/' in FILES:
            self.send_header('X-KEV-Farm','1')
        if '/paused/' in FILES:
            self.send_header('X-KEV-Paused','1')
        if '/shared/' in FILES:
            self.send_header('X-KEV-Shared','1')
        self.send_header('Content-Length', str(len(data)))
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Content-Security-Policy', "default-src 'none'; script-src 'self'; "
                         "style-src 'self' 'unsafe-inline'; connect-src 'self'; img-src data:; "
                         "frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *_):
        pass


class Server(ThreadingHTTPServer):
    request_queue_size = 64

    def get_request(self):
        conn, addr = super().get_request()
        conn.settimeout(3)
        return conn, addr


if __name__ == '__main__':
    os.chdir(Path(__file__).resolve().parent)
    # Docker publishes this private bridge port only on host loopback.
    bind = '0.0.0.0' if os.getenv('OBSERVER_DOCKER') == '1' else '127.0.0.1'
    Server((bind,int(os.getenv('PORT', '8000'))),Viewer).serve_forever()
