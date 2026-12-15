"""Serve the Studio editor and its current board state over loopback."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
from threading import Condition, Thread
from urllib.parse import parse_qs, urlsplit

HOST = '127.0.0.1'
PORT = 18767
URL = f'http://{HOST}:{PORT}'
MAX_STATE = 32 * 1024 * 1024


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    disable_nagle_algorithm = True
    timeout = 5

    def log_message(self, *args):
        pass

    def reply(self, status, body=b'', kind='application/json', revision=None):
        if status >= 400:
            self.close_connection = True
        self.send_response(status)
        self.send_header('Content-Type', kind)
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Cross-Origin-Resource-Policy', 'same-origin')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Length', str(len(body)))
        if revision is not None:
            self.send_header('X-Board-Revision', str(revision))
        self.end_headers()
        if body:
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

    def valid_host(self):
        return self.headers.get_all('Host') == [f'{HOST}:{self.server.server_port}']

    def do_GET(self):
        if not self.valid_host() or self.headers.get('Sec-Fetch-Site') == 'cross-site':
            return self.reply(403)
        url = urlsplit(self.path)
        if url.path == '/':
            return self.reply(200, self.server.html, 'text/html; charset=utf-8')
        if url.path != '/state':
            return self.reply(404)
        params = parse_qs(url.query)
        after = params.get('after')
        with self.server.lock:
            if params.get('wait') == ['1']:
                self.server.lock.wait_for(
                    lambda: self.server.closing or after != [str(self.server.state[0])], timeout=2)
            revision, body = self.server.state
        if self.server.closing:
            return self.reply(503)
        if after == [str(revision)]:
            return self.reply(204)
        self.reply(200, body, revision=revision)

    def do_POST(self):
        origin = f'http://{HOST}:{self.server.server_port}'
        if not self.valid_host() or self.headers.get_all('Origin') != [origin]:
            return self.reply(403)
        if self.path != '/state' or self.headers.get('Content-Type') != 'application/json':
            return self.reply(415)
        try:
            count = int(self.headers['Content-Length'])
            revision = float(self.headers['X-Board-Revision'])
            session = float(self.headers.get('X-Board-Session', '0'))
            if not math.isfinite(session) or not 0 <= session <= revision:
                return self.reply(400)
            if not 0 < count <= MAX_STATE or not math.isfinite(revision):
                return self.reply(400)
            body = self.rfile.read(count)
            data = json.loads(body)
            if data is not None and not (isinstance(data, dict) and isinstance(data.get('project'), dict)):
                return self.reply(400)
        except (TypeError, ValueError, OSError):
            return self.reply(400)
        with self.server.lock:
            # A minimized editor must not clear a newer tab's active capture.
            if session < self.server.session:
                return self.reply(409)
            if session > self.server.session or revision > self.server.state[0]:
                self.server.session = session
                self.server.state = revision, body
                self.server.lock.notify_all()
        self.reply(204)


class BoardServer:
    def __init__(self, html, port=PORT):
        self.server = ThreadingHTTPServer((HOST, port), Handler)
        self.server.html = html
        self.server.lock = Condition()
        self.server.closing = False
        self.server.session = 0.
        self.server.state = 0., b'null'
        self.thread = Thread(target=self.server.serve_forever, daemon=True)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *args):
        with self.server.lock:
            self.server.closing = True
            self.server.lock.notify_all()
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
