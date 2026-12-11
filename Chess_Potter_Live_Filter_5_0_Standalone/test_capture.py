"""Windows camera negotiation with simulated OpenCV devices."""
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import cv2
import numpy as np

from app import Pipeline


class CaptureTest(unittest.TestCase):
    def setUp(self):
        self.pipe = Pipeline(SimpleNamespace(camera=0, width=1920, height=1080, fps=60))
        self.pipe.stop.wait = lambda delay: self.pipe.stop.is_set()
        self.image = np.zeros((24, 32, 3), np.uint8)

    def finish(self):
        self.pipe.stop.set()
        return True, self.image

    @patch('app.sys.platform', 'win32')
    @patch('app.cv2.VideoCapture')
    def test_warmup_and_one_dropped_frame(self, device):
        frames = iter([(False, None), (True, self.image), (False, None)])
        device.return_value.read.side_effect = lambda: next(frames, None) or self.finish()
        self.pipe.capture()
        self.assertIsNone(self.pipe.error)
        self.assertEqual(self.pipe.count, 2)
        device.assert_called_once_with(0, cv2.CAP_DSHOW)
        device.return_value.release.assert_called_once()

    @patch('app.sys.platform', 'win32')
    @patch('app.cv2.VideoCapture')
    def test_unusable_stream_falls_back_to_defaults(self, device):
        cameras = [MagicMock() for _ in range(6)]
        for camera in cameras:
            camera.read.return_value = (False, None)
        cameras[-1].read.side_effect = self.finish
        device.side_effect = cameras
        self.pipe.capture()
        self.assertIsNone(self.pipe.error)
        self.assertEqual(self.pipe.count, 1)
        device.assert_called_with(0, cv2.CAP_MSMF)
        cameras[-1].set.assert_not_called()
        for camera in cameras:
            camera.release.assert_called_once()

    @patch('app.sys.platform', 'win32')
    @patch('app.cv2.VideoCapture')
    def test_busy_camera_stops_retrying(self, device):
        device.return_value.isOpened.return_value = False
        self.pipe.capture()
        self.assertIn('Camera 0', self.pipe.error)
        self.assertEqual(device.call_count, 6)
