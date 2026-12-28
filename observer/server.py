"""Fixed GET endpoints only. No path traversal, form handling or learner RPC."""
import gzip
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlsplit

FILES = {'/': ('index.html', 'text/html; charset=utf-8'),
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


class Viewer(BaseHTTPRequestHandler):
    def do_GET(self):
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


class Server(HTTPServer):
    request_queue_size = 64

    def get_request(self):
        conn, addr = super().get_request()
        conn.settimeout(3)
        return conn, addr


if __name__ == '__main__':
    Server(('0.0.0.0',8000),Viewer).serve_forever()
