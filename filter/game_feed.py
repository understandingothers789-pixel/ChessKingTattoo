"""Authenticated loopback snapshots of the latest processed camera frame."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import hmac
import re
import secrets
import threading
import time

import cv2

PORT = 18766
KEY = Path.home() / '.ChessKingTattoo' / 'mittens.key'


class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    disable_nagle_algorithm = True
    timeout = 4

    def log_message(self, *args):
        pass

    def allowed(self):
        return (self.headers.get_all('Host') == [f'127.0.0.1:{self.server.server_port}']
                and self.headers.get_all('Origin') == ['null']
                and self.path in ('/v1/status', '/v1/frame'))

    def reply(self, code, data=b'', mime='text/plain'):
        self.send_response(code)
        if self.allowed():
            self.send_header('Access-Control-Allow-Origin', 'null')
            self.send_header('Access-Control-Allow-Methods', 'GET')
            self.send_header('Access-Control-Allow-Headers', 'X-Mittens')
            self.send_header('Access-Control-Max-Age', '600')
            if self.headers.get('Access-Control-Request-Private-Network') == 'true':
                self.send_header('Access-Control-Allow-Private-Network', 'true')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Type', mime)
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        if data:
            self.wfile.write(data)

    def do_OPTIONS(self):
        self.reply(204 if self.allowed() and self.headers.get('Access-Control-Request-Method') == 'GET' else 403)

    def do_GET(self):
        if not self.allowed():
            return self.reply(403)
        if self.path == '/v1/status':
            return self.reply(200, b'ChessKingTattoo/1')
        feed = self.server.feed
        if not feed.authorized(self.headers.get('X-Mittens', '')):
            return self.reply(403)
        data = feed.snapshot()
        self.reply(200 if data else 204, data, 'image/jpeg')


class GameFeed:
    def __init__(self, port=PORT, path=KEY):
        self.path = path
        self.lock = threading.Lock()
        self.encoder = threading.Lock()
        self.latest = None
        self.cached = b''
        self.encoded = 0.
        self.used = {}
        self.key = None
        if path.is_file():
            key = path.read_text('ascii').strip()
            if re.fullmatch('[0-9a-f]{64}', key):
                self.key = key
        self.server = ThreadingHTTPServer(('127.0.0.1', port), Handler)
        self.server.feed = self
        self.port = self.server.server_port
        self.thread = threading.Thread(target=self.server.serve_forever, args=(.1,), daemon=True)
        self.thread.start()

    def pairing_key(self, replace=False):
        with self.lock:
            if replace or self.key is None:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                key = secrets.token_hex(32)
                tmp = self.path.with_suffix('.' + secrets.token_hex(8))
                tmp.touch(mode=0o600, exist_ok=False)
                tmp.write_text(key, encoding='ascii')
                tmp.replace(self.path)
                self.key = key
                self.used.clear()
            return self.key

    def authorized(self, header):
        if not re.fullmatch(r'[0-9]{13}:[0-9a-f]{32}:[0-9a-f]{64}', header):
            return False
        stamp, nonce, mac = header.split(':')
        now = int(time.time()*1000)
        if abs(now-int(stamp)) > 5000:
            return False
        with self.lock:
            if not self.key or nonce in self.used:
                return False
            message = f'/v1/frame:{stamp}:{nonce}'.encode()
            expected = hmac.digest(bytes.fromhex(self.key), message, 'sha256').hex()
            if not hmac.compare_digest(expected, mac):
                return False
            if len(self.used) >= 512:
                self.used = {k:v for k,v in self.used.items() if v >= now}
                if len(self.used) >= 512:
                    return False
            self.used[nonce] = int(stamp)+5000
            return True

    def publish(self, frame):
        # The producer never mutates published frames. Keep just a reference.
        self.latest = (time.monotonic(), frame)

    def snapshot(self):
        with self.encoder:
            item = self.latest
            now = time.monotonic()
            if not item or now-item[0] > .5:
                return b''
            if now-self.encoded >= 1/30:
                frame = item[1]
                h, w = frame.shape[:2]
                scale = min(640/w, 480/h, 1.)
                if scale < 1:
                    frame = cv2.resize(frame, (max(1, round(w*scale)), max(1, round(h*scale))))
                ok, data = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 87])
                self.cached = data.tobytes() if ok else b''
                self.encoded = now
            return self.cached

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.latest = None
