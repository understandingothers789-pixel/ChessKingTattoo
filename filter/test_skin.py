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

    def frame(self, yaw=0, roll=0, error=(0., 0.), blank=False, learn=True,
              down=0., recovering=False):
        self.t += 1/60
        rotation = cv2.Rodrigues(np.radians([-down, yaw, roll]))[0]
        basis = DENSITY * rotation[:, :2]
        transform = rotation[:2, :2].T
        matrix = np.column_stack((transform, self.center - transform @ self.center))
        plane = cv2.warpAffine(self.image, matrix, self.image.shape)
        if blank:
            plane[:] = 130
        frame = cv2.cvtColor(plane, cv2.COLOR_GRAY2BGR)
        pose = Projection(self.center + error, basis, np.zeros((4, 2)), np.zeros((4, 2)))
        return self.tracker.refine(frame, self.patch, pose, rotation, self.t, learn, recovering)

    def test_recovery_uses_frozen_skin_and_rejects_blank_frame(self):
        for _ in range(6):
            self.frame()
        anchor = self.tracker.guard
        for i in range(25):
            self.frame(error=(1., -1.), recovering=True)
            self.assertTrue(self.tracker.confirmed)
            self.assertIs(self.tracker.guard, anchor)
        self.frame(blank=True, recovering=True)
        self.assertFalse(self.tracker.confirmed)
        self.assertEqual(len(self.tracker.views), 1)

    def test_downward_views_round_trip(self):
        for down in (0., 14., 28., 42., 56.):
            for _ in range(6):
                self.frame(down=down)
        self.assertIn((0, 4), self.tracker.views)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'down.npz'
            self.tracker.save(path)
            self.tracker.load(self.location, path)
            self.frame(down=56.)
            self.assertEqual(self.tracker.status, 'Skin locked')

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

    def test_frontal_view_requires_four_consistent_images(self):
        for _ in range(3):
            self.frame(blank=True)
        self.frame()
        self.assertFalse(self.tracker.views)
        for _ in range(3):
            self.frame()
        self.assertIn((0, 0), self.tracker.views)

    def test_missed_matches_keep_local_correction_then_ease_it_out(self):
        for _ in range(5):
            self.frame()
        for _ in range(6):
            locked = self.frame(error=(5., 0.))
        for i in range(1, 4):
            moved = self.frame(error=(5.+i, i), blank=True)
            np.testing.assert_allclose(moved.center, locked.center + i, atol=.01)
        xs = [self.frame(error=(8., 3.), blank=True).center[0] for _ in range(12)]
        self.assertAlmostEqual(xs[-1], self.center[0]+8)
        self.assertTrue(np.all(np.diff(xs) >= 0))
        self.assertLess(max(np.diff(xs)), .85)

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

    def test_profile_with_duplicate_views_preserves_current_state(self):
        for _ in range(5):
            self.frame()
        previous = self.tracker.views
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'profile.npz'
            np.savez(path, location=self.location, keys=[[0, 0], [0, 0]],
                     patches=np.zeros((2, SIZE, SIZE), np.float32))
            with self.assertRaises(ValueError):
                self.tracker.load(self.location, path)
        self.assertIs(self.tracker.views, previous)


if __name__ == '__main__':
    unittest.main()
