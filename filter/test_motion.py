"""Regression checks for frame alignment without camera hardware."""
import unittest
from unittest.mock import patch

import cv2
import numpy as np

from motion import Adaptive, FLOW_ANCHORS, motion_bridge
from pose3d import UPPER


class MotionBridgeTest(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(555)
        noise = rng.integers(0, 256, (360, 480), dtype=np.uint8)
        coarse = rng.integers(0, 256, (45, 60), dtype=np.uint8)
        coarse = cv2.resize(coarse, (480, 360), interpolation=cv2.INTER_CUBIC)
        self.image = cv2.addWeighted(cv2.GaussianBlur(noise, (5, 5), 0), .4,
                                     coarse, .6, 0)
        self.points = np.zeros((478, 3), np.float32)
        forehead = np.isin(FLOW_ANCHORS, UPPER)
        self.points[FLOW_ANCHORS[forehead], :2] = np.column_stack((
            np.linspace(140, 340, forehead.sum()),
            rng.uniform(95, 145, forehead.sum()),
        ))
        self.points[FLOW_ANCHORS[~forehead], :2] = rng.uniform(
            (140, 160), (340, 245), ((~forehead).sum(), 2))
        self.points[[33, 263], :2] = [[140, 170], [340, 170]]

    def test_translation_roll_and_foreshortening(self):
        cases = {
            "translation": ([[1., 0.], [0., 1.]], [10, -9]),
            "fast translation": ([[1., 0.], [0., 1.]], [16, -9]),
            "roll": (cv2.getRotationMatrix2D((0, 0), 8, 1)[:, :2], [0, 0]),
            "turn": ([[.87, .03], [.01, 1.02]], [6, -4]),
        }
        for name, (linear, shift) in cases.items():
            with self.subTest(motion=name):
                linear = np.asarray(linear)
                pivot = np.array([240, 180])
                offset = pivot + shift - linear @ pivot
                matrix = np.column_stack((linear, offset))
                moved = cv2.warpAffine(self.image, matrix, (480, 360))
                actual = motion_bridge(self.image, moved, self.points, 480, 360)
                self.assertIsNotNone(actual)
                expected = self.points[FLOW_ANCHORS, :2] @ linear.T + offset
                error = np.linalg.norm(actual[FLOW_ANCHORS, :2] - expected, axis=1)
                self.assertLess(error.mean(), 1.)

    def test_recovery_tracks_motion_and_expires_without_a_detection(self):
        tracker = Adaptive()
        tracker.update(self.points, 0., .15, self.image, 480, 360)
        for i in range(1, 5):
            moved = cv2.warpAffine(self.image, np.float32([[1, 0, 2*i], [0, 1, 0]]), (480, 360))
            estimate = tracker.update(None, i*.04, .15, moved, 480, 360)
            self.assertIsNotNone(estimate)
            np.testing.assert_allclose(estimate[33, :2], self.points[33, :2] + [2*i, 0], atol=.3)
        self.assertIsNone(tracker.update(None, .20, .15, moved, 480, 360))

    def test_recovery_rejects_blank_image(self):
        tracker = Adaptive()
        tracker.update(self.points, 0., .15, self.image, 480, 360)
        self.assertIsNone(tracker.update(None, .02, .15, np.zeros_like(self.image), 480, 360))

    def test_prediction_reused_only_for_same_frame_and_starting_pose(self):
        tracker = Adaptive()
        moved = np.roll(self.image, 4, axis=1)
        tracker.update(self.points, 0., .15, self.image, 480, 360)
        with patch('motion.motion_bridge', wraps=motion_bridge) as flow:
            predicted = tracker.predict(moved, 480, 360)
            self.assertIsNotNone(predicted)
            self.assertIs(tracker.update(None, .02, .15, moved, 480, 360), predicted)
            self.assertEqual(flow.call_count, 1)
            tracker.predict(moved, 480, 360)
            tracker.predict(moved.copy(), 480, 360)
            tracker.predict(moved, 960, 720)
            self.assertEqual(flow.call_count, 4)
            tracker.reset()
            self.assertIsNone(tracker.predict(moved, 480, 360))

    def test_extra_recovery_needs_continued_skin_and_expires(self):
        tracker = Adaptive()
        tracker.update(self.points, 0., .15, self.image, 480, 360)
        for i in range(1, 21):
            t = i * .04
            self.assertIsNotNone(tracker.update(None, t, .15, self.image, 480, 360))
            tracker.skin_confirmed = t
            if t < .7:
                self.assertAlmostEqual(tracker.recovery_visibility(t), 1.)
                self.assertEqual(tracker.recovery_visibility(t + .18), 0.)
        self.assertEqual(tracker.recovery_visibility(.8), 0.)
        self.assertIsNone(tracker.update(None, .84, .15, self.image, 480, 360))

    def test_low_texture_noise_damping_and_release(self):
        image = np.zeros_like(self.image)
        tracker = Adaptive()
        tracker.update(self.points, 0., .15, image, 480, 360)
        for i in range(1, 11):
            noisy = self.points + [(-1)**i, 0., 0.]
            pose = tracker.update(noisy, i/60, .15, image, 480, 360)
            self.assertLess(abs(pose[33, 0] - self.points[33, 0]), .3)
        moved = self.points + [8., 0., 0.]
        pose = tracker.update(moved, 11/60, .15, image, 480, 360)
        np.testing.assert_allclose(pose, moved)

    def test_long_recovery_fades_before_tracking_expires(self):
        tracker = Adaptive()
        tracker.update(self.points, 0., .15, self.image, 480, 360)
        alpha = [tracker.recovery_visibility(i/60) for i in range(12)]
        self.assertEqual(alpha[:5], [1.] * 5)
        self.assertEqual(alpha[-1], 0.)
        self.assertLessEqual(max(abs(np.diff(alpha))), .25)

    def test_suppress_stationary_noise_without_delaying_a_pan(self):
        tracker = Adaptive()
        tracker.update(self.points, 0., .15, self.image, 480, 360)
        for i in range(1, 11):
            noisy = self.points + [(-1)**i, 0., 0.]
            estimate = tracker.update(noisy, i/60, .15, self.image, 480, 360)
            self.assertLess(abs(estimate[33, 0] - self.points[33, 0]), .3)
        moved = cv2.warpAffine(self.image, np.float32([[1, 0, 12], [0, 1, 0]]), (480, 360))
        actual = self.points + [12., 0., 0.]
        estimate = tracker.update(actual, 11/60, .15, moved, 480, 360)
        np.testing.assert_allclose(estimate[33], actual[33], atol=.3)

    def test_tracking_loss_rejects_transform(self):
        blank = np.zeros_like(self.image)
        self.assertIsNone(motion_bridge(self.image, blank, self.points, 480, 360))


if __name__ == "__main__":
    unittest.main()
