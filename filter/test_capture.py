"""Windows camera negotiation with simulated OpenCV devices."""
import unittest
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import cv2
import numpy as np

from app import FaceRetry, Pipeline, preview_frame


class FaceRetryTest(unittest.TestCase):
    def setUp(self):
        self.retry = FaceRetry()
        self.frame = np.full((480, 640, 3), 48, np.uint8)
        p = np.r_[np.linspace(-100., 100., 468), np.zeros(10)]
        self.points = np.column_stack((320+p, 240-p, p/4))
        self.detect = MagicMock()
        self.retry.update(self.points, self.frame, 0., self.detect)
        self.detect.assert_not_called()

    def result(self, shift):
        points = (self.points - [320., 240., 0.] + [shift, 0., 0.])/330.
        return SimpleNamespace(face_landmarks=[
            [SimpleNamespace(x=x+.5, y=y+.5, z=z) for x, y, z in points]])

    def test_retry_maps_fresh_detection_to_camera_and_preserves_lighting(self):
        self.detect.return_value = self.result(9.)
        found = self.retry.update(None, self.frame, .033, self.detect)
        np.testing.assert_allclose(found, self.points + [9., 0., 0.])
        crop = self.detect.call_args.args[0]
        self.assertEqual(crop.shape, (448, 448, 3))
        self.assertGreater(crop.mean(), 48)
        self.assertTrue(np.all(self.frame == 48))

    def test_retry_rejects_distant_face_and_expires_after_misses(self):
        self.detect.return_value = self.result(100.)
        self.assertIsNone(self.retry.update(None, self.frame, .02, self.detect))
        self.detect.return_value = SimpleNamespace(face_landmarks=[])
        self.assertIsNone(self.retry.update(None, self.frame, .30, self.detect))
        self.assertIsNone(self.retry.update(None, self.frame, .36, self.detect))
        self.assertEqual(self.detect.call_count, 2)

    def test_retry_discards_old_camera_coordinates_after_resize(self):
        self.assertIsNone(self.retry.update(None, self.frame[::2], .02, self.detect))
        self.assertIsNone(self.retry.update(None, self.frame, .04, self.detect))
        self.detect.assert_not_called()


class CaptureTest(unittest.TestCase):
    def setUp(self):
        self.pipe = Pipeline(SimpleNamespace(camera=0, width=1920, height=1080, fps=60,
                                             obs_bridge=True, tracking_width=768))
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

    @patch('app.cv2.VideoCapture')
    def test_incompatible_camera_modes_never_reach_native_output(self, device):
        cameras = [MagicMock() for _ in range(3)]
        cameras[0].read.return_value = True, self.image.astype(np.uint16)
        cameras[1].read.return_value = True, np.zeros((1, 3841, 3), np.uint8)
        cameras[2].read.side_effect = self.finish
        device.side_effect = cameras
        self.pipe.capture()
        self.assertIsNone(self.pipe.error)
        self.assertEqual(self.pipe.count, 1)
        self.assertIs(self.pipe.frame[2], self.image)
        for camera in cameras:
            camera.release.assert_called_once()

    def test_empty_worker_error_still_stops_the_application(self):
        self.pipe.fail(TimeoutError())
        self.assertEqual(self.pipe.snapshot()[2], 'TimeoutError')
        self.assertTrue(self.pipe.stop.is_set())

    def test_shared_resize_is_exact_and_does_not_rewind(self):
        self.pipe.args.tracking_width = 16
        first = (1, .01, self.image)
        second = (2, .02, self.image + 70)
        with patch('app.cv2.resize', wraps=cv2.resize) as resize:
            with ThreadPoolExecutor(2) as workers:
                a, b = workers.map(self.pipe.tracking_images, [second, second])
            self.assertIs(a[1], b[1])
            self.assertEqual(resize.call_count, 1)
            self.assertFalse(self.pipe.tracking_images(first)[1].any())
            self.assertIs(self.pipe.tracking_images(second)[1], a[1])
            self.assertEqual(resize.call_count, 2)
        self.assertEqual(a[1].shape, (12, 16))
        self.assertTrue(np.all(a[1] == 70))
        self.image[:] = 99
        third = self.pipe.tracking_images((3, .03, self.image[:, :12]))
        self.assertEqual(third[1].shape, (24, 12))
        self.assertTrue(np.all(third[1] == 99))

    def test_preview_scaling_leaves_camera_and_full_view_intact(self):
        frame = np.zeros((1080, 1920, 3), np.uint8)
        frame[:10, :10] = 100
        frame[-10:, -10:] = 200
        original = frame.copy()
        for w, h in [(1280, 720), (640, 360)]:
            preview = preview_frame(frame, (w, h))
            self.assertEqual(preview.shape, (h, w, 3))
            self.assertEqual(preview[0, 0, 0], 100)
            self.assertEqual(preview[-1, -1, 0], 200)
        np.testing.assert_array_equal(frame, original)
