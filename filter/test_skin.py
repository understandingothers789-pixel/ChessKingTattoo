"""Exercise local alignment on a known rotating surface and unreliable images."""
from pathlib import Path
import tempfile
import unittest
import zlib
from unittest.mock import patch

import cv2
import numpy as np

from forehead import Forehead, Projection
from skin import DENSITY, SIZE, FrontalAnchor, SkinTracker, displacement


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
              down=0., recovering=False, pose_roll=0., pose_scale=1.):
        self.t += 1/60
        rotation = cv2.Rodrigues(np.radians([-down, yaw, roll]))[0]
        basis = DENSITY * rotation[:, :2]
        transform = rotation[:2, :2].T
        matrix = np.column_stack((transform, self.center - transform @ self.center))
        plane = cv2.warpAffine(self.image, matrix, self.image.shape)
        if blank:
            plane[:] = 130
        frame = cv2.cvtColor(plane, cv2.COLOR_GRAY2BGR)
        # Perturb only the model. The image above retains the true pose.
        basis = pose_scale * basis @ cv2.getRotationMatrix2D((0, 0), pose_roll, 1.)[:, :2]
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

    def test_first_turn_corrects_cross_and_base_without_a_saved_side_view(self):
        self.patch.samples = np.array([[0., -.21, 0.], [0., .21, 0.]])
        for _ in range(6):
            self.frame()
        for yaw, down in ((32., 0.), (-36., 0.), (0., 42.)):
            pose = self.frame(yaw=yaw, down=down, error=(6., -3.), learn=False,
                              pose_roll=1.5, pose_scale=1.015)
            rotation = cv2.Rodrigues(np.radians([-down, yaw, 0.]))[0]
            truth = self.center + self.patch.samples @ (DENSITY * rotation[:, :2])
            self.assertFalse(self.tracker.front_locked)
            self.assertEqual(self.tracker.status, 'Skin locked')
            np.testing.assert_allclose(pose.samples, truth, atol=.35)
        self.assertEqual(len(self.tracker.views), 1)

    def test_learned_side_recovers_if_front_match_fails(self):
        for _ in range(6):
            self.frame()
        for _ in range(5):
            self.frame(yaw=32., pose_roll=1.5, pose_scale=1.015)
        with patch.object(self.tracker.frontal, 'register', return_value=None):
            self.tracker.clear_motion()
            pose = self.frame(yaw=32., error=(8., 1.))
            self.assertIn(self.tracker.active_view, self.tracker.side_anchors)
            np.testing.assert_allclose(pose.center, self.center, atol=.3)
            np.testing.assert_allclose(pose.basis[1], [0., DENSITY], atol=1.)
        self.tracker.reset()
        self.assertFalse(self.tracker.side_anchors)

    def test_grazing_view_does_not_replace_guard_or_learn(self):
        for _ in range(6):
            self.frame()
        guard = self.tracker.guard
        for _ in range(6):
            self.frame(yaw=72.)
        self.assertIs(self.tracker.guard, guard)
        self.assertEqual(len(self.tracker.views), 1)
        self.frame(yaw=72., recovering=True)
        self.assertFalse(self.tracker.confirmed)

    def test_rejects_inconsistent_second_sample(self):
        for _ in range(6):
            self.frame()
        reference = self.tracker.views[0, 0]
        with patch('skin._extract', side_effect=[reference, np.flipud(reference), np.flipud(reference)]):
            self.frame(yaw=32.)
        self.assertEqual(self.tracker.status, 'Pose only')
        self.assertFalse(self.tracker.pending)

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
        self.assertIsNone(FrontalAnchor(bands).register(bands))
        self.assertIsNone(FrontalAnchor(bands, soft=True).register(bands))

    def test_grain_and_a_moving_shadow_alone_cannot_calibrate(self):
        rng = np.random.default_rng(987)
        x = np.arange(340)
        for i in range(30):
            shade = 95 + 40*np.tanh((x - 170 + i/2)/18)
            self.image = np.uint8(shade + rng.normal(0, 2., self.image.shape))
            self.frame()
        self.assertFalse(self.tracker.views)

    def test_dim_texture_fallback_and_reset(self):
        for _ in range(6):
            self.frame()
        original = self.tracker.views[0, 0].copy()
        with patch.object(self.tracker.frontal, 'register', return_value=None):
            pose = self.frame(error=(4., -2.))
            self.assertTrue(self.tracker.front_locked)
            np.testing.assert_allclose(pose.center, self.center, atol=.2)
            self.assertIn((0, 0), self.tracker.soft_anchors)
            self.frame(blank=True)
            self.assertFalse(self.tracker.front_locked)
            self.assertIsNone(self.tracker.previous_pose)
        np.testing.assert_array_equal(original, self.tracker.views[0, 0])
        self.tracker.reset()
        self.assertFalse(self.tracker.soft_anchors)

    def test_dim_stationary_skin_then_sudden_pan(self):
        self.patch.samples = np.array([[0., -.22, 0.], [0., .22, 0.]])
        rng = np.random.default_rng(337)
        detail = (self.image.astype(float)-self.image.mean())/self.image.std()
        shade = .75 + .22*np.tanh((170-np.arange(340))/24)
        errors = []
        for i in range(70):
            gray = (150 + 1.65*detail)*shade + rng.normal(0., 1.75, detail.shape)
            self.image = np.uint8(gray)
            shift = rng.normal(0., .65, 2) if i >= 6 else np.zeros(2)
            pose = self.frame(error=shift)
            if i >= 10:
                errors.append(pose.samples - self.center)
        jitter = np.sqrt(np.mean(np.sum(np.diff(errors, axis=0)**2, axis=2), axis=0))
        self.assertLess(max(jitter), .32, jitter)
        self.assertTrue(self.tracker.front_locked)
        self.image = np.roll(self.image, 7, axis=1)
        moved = self.frame(error=(7., 0.))
        np.testing.assert_allclose(moved.center, self.center + [7., 0.], atol=.45)

    def test_front_reacquires_after_repeated_alternating_turns(self):
        for _ in range(6):
            self.frame()
        original = self.tracker.views[0, 0].copy()
        for side in (-1, 1, -1, 1):
            for yaw in (16, 32, 48, 32, 16):
                for _ in range(5):
                    self.frame(yaw=side*yaw)
            # Return with a larger pose error than the old search allowed.
            pose = self.frame(error=(side*9., -2.))
            self.assertTrue(self.tracker.front_locked)
            np.testing.assert_allclose(pose.center, self.center, atol=.20)
        np.testing.assert_array_equal(original, self.tracker.views[0, 0])

    def test_profile_reacquires_without_previous_motion(self):
        for _ in range(6):
            self.frame()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'profile.npz'
            self.tracker.save(path)
            self.tracker.load(self.location, path)
            pose = self.frame(error=(8., -3.))
            np.testing.assert_allclose(pose.center, self.center, atol=.2)
        self.frame(blank=True)
        self.assertFalse(self.tracker.front_locked)
        self.tracker.reset()
        self.assertIsNone(self.tracker.frontal)

    def test_front_rejects_unrelated_texture_and_out_of_range_shift(self):
        for _ in range(6):
            self.frame()
        anchor = self.tracker.frontal
        reference = self.tracker.views[0, 0]
        self.assertIsNone(anchor.register(np.roll(reference, 17, axis=0)))
        self.assertIsNone(anchor.register(np.flipud(reference)))
        sparse = np.zeros_like(reference)
        sparse[:48, :48] = reference[:48, :48]
        self.assertIsNone(anchor.register(sparse))

    def test_small_real_motion_and_pose_jitter_at_cross_and_base(self):
        # The real image moves independently of errors in pose translation,
        # rotation and scale. Measure both ends, not just the center.
        self.patch.samples = np.array([[0., -.21, 0.], [0., .21, 0.]])
        rng = np.random.default_rng(567)
        for _ in range(6):
            self.frame()
        errors = []
        for i in range(80):
            shift = np.array([1.5*np.sin(i/8), .8*np.sin(i/5)])
            center = self.center + shift
            image = cv2.warpAffine(self.image, np.column_stack((np.eye(2), shift)), self.image.shape)
            noisy = np.clip(image + rng.normal(0., 2., image.shape), 0, 255).astype(np.uint8)
            frame = cv2.cvtColor(noisy, cv2.COLOR_GRAY2BGR)
            rotation = cv2.Rodrigues(np.radians(rng.normal(0., .5, 3)))[0]
            basis = DENSITY * (1 + rng.normal(0., .006)) * rotation[:, :2]
            guess = center + rng.normal(0., .35, 2)
            pose = Projection(guess, basis, self.patch.samples @ basis + guess, np.zeros((4, 2)))
            self.t += 1/60
            refined = self.tracker.refine(frame, self.patch, pose, rotation, self.t)
            actual = np.vstack((refined.center, refined.samples))
            expected = np.vstack((center, center + self.patch.samples[:, :2]*DENSITY))
            errors.append(actual - expected)
        jitter = np.sqrt(np.mean(np.sum(np.diff(errors, axis=0)**2, axis=2), axis=0))
        self.assertTrue(np.all(jitter < .15), jitter)
        self.assertLess(np.percentile(np.linalg.norm(errors, axis=2), 95), .2)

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

    def test_damaged_profile_does_not_destroy_front_lock(self):
        for _ in range(6):
            self.frame()
        previous = self.tracker.frontal
        with patch('skin.np.load', side_effect=zlib.error('invalid compressed data')):
            with self.assertRaisesRegex(ValueError, 'Damaged skin profile'):
                self.tracker.load(self.location)
        self.assertIs(self.tracker.frontal, previous)
        self.assertTrue(self.tracker.front_locked)


if __name__ == '__main__':
    unittest.main()
