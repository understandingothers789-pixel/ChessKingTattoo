"""Exercise local alignment on a known rotating surface and unreliable images."""
from pathlib import Path
import tempfile
import unittest

import cv2
import numpy as np

from forehead import Forehead, Projection
from skin import DENSITY, SIZE, SkinTracker, displacement


class SkinTest(unittest.TestCase):
    def setUp(self):
        self.tracker = SkinTracker()
        self.location = (-.43, .26)
        self.tracker.reset(self.location)
        noise = np.random.default_rng(25).integers(0, 255, (340, 340), np.uint8)
        self.image = cv2.GaussianBlur(noise, (5, 5), .95)
        self.center = np.array([170., 170.])
        self.patch = Forehead(np.zeros(3), np.eye(3), np.zeros(2), np.zeros(2),
                              np.eye(2), np.zeros((4, 3)), np.zeros((4, 3)), np.ones(1))
        self.t = 0.

    def frame(self, yaw=0, roll=0, error=(0., 0.), blank=False, learn=True):
        self.t += 1/60
        rotation = cv2.Rodrigues(np.radians([0., yaw, roll]))[0]
        basis = DENSITY * rotation[:, :2]
        transform = rotation[:2, :2].T
        matrix = np.column_stack((transform, self.center - transform @ self.center))
        plane = cv2.warpAffine(self.image, matrix, self.image.shape)
        if blank:
            plane[:] = 130
        frame = cv2.cvtColor(plane, cv2.COLOR_GRAY2BGR)
        pose = Projection(self.center + error, basis, np.zeros((4, 2)), np.zeros((4, 2)))
        return self.tracker.refine(frame, self.patch, pose, rotation, self.t, learn)

    def test_rotated_skin_corrects_drift_without_learning_from_recovery(self):
        for _ in range(5):
            self.frame()
        for _ in range(5):
            aligned = self.frame(yaw=18, roll=13, error=(3., -2.), learn=False)
        self.assertEqual(self.tracker.status, 'Skin locked')
        np.testing.assert_allclose(aligned.center, self.center, atol=.35)
        self.assertEqual(len(self.tracker.views), 1)

    def test_low_contrast_and_occlusion(self):
        for _ in range(6):
            self.frame(blank=True)
        self.assertFalse(self.tracker.views)
        for _ in range(5):
            self.frame()
        self.frame(error=(3., 1.))
        for _ in range(15):
            output = self.frame(yaw=18, blank=True)
        self.assertEqual(self.tracker.status, 'Pose only')
        np.testing.assert_allclose(output.center, self.center, atol=.1)
        self.assertEqual(len(self.tracker.views), 1)

    def test_repeating_patterns_are_ambiguous(self):
        bands = np.tile(np.arange(SIZE, dtype=np.float32) % 4 * 10, (SIZE, 1))
        self.assertIsNone(displacement(bands, bands))

    def test_multiple_views_round_trip_and_incompatible_placement(self):
        for angle in (0, 16, 32, -16):
            for _ in range(5):
                self.frame(yaw=angle)
        self.assertEqual(len(self.tracker.views), 4)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'profile.npz'
            self.tracker.save(path)
            self.tracker.reset()
            with self.assertRaises(ValueError):
                self.tracker.load((.43, .26), path)
            self.tracker.load(self.location, path)
            self.assertEqual(len(self.tracker.views), 4)
            self.frame(yaw=32)
            self.assertEqual(self.tracker.status, 'Skin locked')


if __name__ == '__main__':
    unittest.main()
