import hmac
import http.client
from pathlib import Path
import secrets
import tempfile
import time
import unittest
from unittest.mock import patch

import cv2
import numpy as np

from game_feed import GameFeed


class GameTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.feed = GameFeed(0, Path(temp.name)/'key')
        self.addCleanup(self.feed.close)
        self.conn = http.client.HTTPConnection('127.0.0.1', self.feed.port, timeout=2)
        self.addCleanup(self.conn.close)

    def signed(self, age=0):
        tag = f'{int(time.time()*1000)-age}:{secrets.token_hex(16)}'
        key = bytes.fromhex(self.feed.pairing_key())
        return tag + ':' + hmac.digest(key, ('/v1/frame:'+tag).encode(), 'sha256').hex()

    def get(self, proof='', **headers):
        self.conn.request('GET', '/v1/frame', headers={'Origin':'null', 'X-Mittens':proof, **headers})
        response = self.conn.getresponse()
        return response.status, response.read()

    def test_reject_unauthorized(self):
        self.assertEqual(self.get()[0],403)
        self.assertEqual(self.get(self.signed(), Origin='https://example.org')[0],403)
        self.assertEqual(self.get(self.signed(), Host='example.org')[0],403)
        self.assertEqual(self.get(self.signed(9000))[0],403)
        self.assertEqual(self.get('0'*64)[0],403)
        token = self.signed()
        self.assertEqual(self.get(token)[0],204)
        self.assertEqual(self.get(token)[0],403)
        token = self.signed()
        self.feed.pairing_key(True)
        self.assertEqual(self.get(token)[0],403)

    def test_latest_only_and_demand(self):
        frame = np.full((1080,1920,3), (10,30,180), np.uint8)
        with patch.object(cv2,'imencode', wraps=cv2.imencode) as encode:
            self.feed.publish(np.zeros_like(frame))
            self.feed.publish(frame)
            self.get('invalid')
            encode.assert_not_called()
            status, data = self.get(self.signed())
            self.assertEqual(status,200)
            image = cv2.imdecode(np.frombuffer(data,np.uint8),1)
            self.assertEqual(image.shape,(360,640,3))
            np.testing.assert_allclose(image[10,10], [10,30,180], atol=3)
            self.assertIs(self.feed.latest[1], frame)
            self.feed.latest = (time.monotonic()-1,frame)
            self.assertEqual(self.get(self.signed())[0],204)

    def test_key_survives_restart(self):
        key = self.feed.pairing_key()
        other = GameFeed(0,self.feed.path)
        self.addCleanup(other.close)
        self.assertEqual(other.pairing_key(),key)
