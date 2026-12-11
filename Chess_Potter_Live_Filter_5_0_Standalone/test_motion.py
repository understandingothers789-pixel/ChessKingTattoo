"""Regression checks for frame alignment without camera hardware."""
import unittest

import cv2
import numpy as np

from motion import FLOW_ANCHORS, motion_bridge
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

    def test_tracking_loss_rejects_transform(self):
        blank = np.zeros_like(self.image)
        self.assertIsNone(motion_bridge(self.image, blank, self.points, 480, 360))


if __name__ == "__main__":
    unittest.main()
