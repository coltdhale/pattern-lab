"""Fixed-destination proxy for the chat API, with no generic forwarding."""
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os

HOST = os.getenv('OLLAMA_HOST', 'ollama')
PORT = int(os.getenv('OLLAMA_PORT', '11434'))

class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path != '/api/chat':
            self.send_error(404); return
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 < length <= 65536:
                self.send_error(413); return
            data = self.rfile.read(length)
            conn = http.client.HTTPConnection(HOST, PORT, timeout=90)
            conn.request('POST', '/api/chat', data, {'Content-Type': 'application/json'})
            response = conn.getresponse()
            self.send_response(response.status)
            self.send_header('Content-Type', response.getheader('Content-Type', 'application/x-ndjson'))
            self.send_header('Connection', 'close')
            self.end_headers()
            while True:
                chunk = response.readline(65536)
                if not chunk: break
                self.wfile.write(chunk); self.wfile.flush()
            conn.close()
        except (OSError, ValueError):
            self.close_connection = True

if __name__ == '__main__':
    ThreadingHTTPServer(('0.0.0.0', 8080), Handler).serve_forever()
