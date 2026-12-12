"""Exercise the real preset against the reference face bundled with the model."""
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import cv2
import numpy as np
from mediapipe.tasks.cc.vision.face_geometry.proto.geometry_pipeline_metadata_pb2 import (
    GeometryPipelineMetadata,
)

from forehead import make_decal
from geometry import load_prop
from motion import FLOW_ANCHORS, motion_bridge
from pose3d import reference_quad, rigid_fit, span
from renderer import Temporal, composite, filter_texture, projection
from skin import SkinTracker

BASE = Path(__file__).resolve().parent


class ForeheadTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with ZipFile(BASE / "face_landmarker.task") as model:
            metadata = model.read("geometry_pipeline_metadata_landmarks.binarypb")
        mesh = GeometryPipelineMetadata.FromString(metadata).canonical_mesh
        face = np.asarray(mesh.vertex_buffer).reshape(-1, 5)[:, :3] * [1, -1, -1]
        face *= 200 / span(face)
        cls.pivot = np.array([320, 300, 0])
        cls.face = face + cls.pivot - face[[33, 263]].mean(0)
        cls.triangles = np.asarray(mesh.index_buffer).reshape(-1, 3)
        cls.asset = load_prop(BASE / 'art/King-Original.png')
        # Fixed placement independent of the user's saved slider edits.
        cls.placement = (-.43, .263636, .449205, 0.)
        cls.surface = make_decal(cls.face, cls.asset.shape, *cls.placement)

    def rotate(self, angle, axis=1):
        rotation = cv2.Rodrigues(np.eye(3)[axis] * np.radians(angle))[0]
        return (self.face - self.pivot) @ rotation + self.pivot

    def project(self, points, curved=True):
        return projection(self.surface, self.face, points,
                          rigid_fit(self.face, points), perspective=curved)

    def test_all_designs_render_with_motion_and_highlights(self):
        folder = Path(__file__).parent
        for name in ('Original', 'Engraved', 'Weathered', 'Stencil'):
            asset = self.asset if name == 'Original' else load_prop(folder / 'art' / f'King-{name}.png')
            surface = make_decal(self.face, asset.shape, *self.placement)
            pose = projection(surface, self.face, self.face, rigid_fit(self.face, self.face))[0]
            frame = np.full((480, 640, 3), 212, np.uint8)
            composite(frame, filter_texture(asset, 90), surface, pose, .85, self.face,
                      motion=np.array([8., -4.]))
            self.assertGreater(np.count_nonzero(frame != 212), 100)
            self.assertTrue(np.all(frame[:30] == 212))

    def test_skin_coordinates_on_turn_and_tilt(self):
        # Sample the mesh independently of the fitted patch, then ask which
        # texture coordinates the renderer paints on those same skin points.
        quad = reference_quad(self.face[:, :2], self.asset.shape, *self.placement)
        edges = quad[[1, 3]] - quad[0]
        bary = np.array([(i, j, 10-i-j) for i in range(11) for j in range(11-i)]) / 10
        samples = bary @ self.face[self.triangles]
        uv = (samples[:, :, :2] - quad[0]) @ np.linalg.inv(edges)
        inside = ((uv > 0) & (uv < 1)).all(axis=2)
        self.assertGreater(inside.sum(), 50)
        for axis in (0, 1):
            for angle in (-35, 35):
                with self.subTest(axis=axis, angle=angle):
                    face = self.rotate(angle, axis)
                    projected, _, _ = self.project(face)
                    x, y = (bary @ face[self.triangles])[inside, :2].T.astype(np.float32)
                    u, v, visible = self.surface.inverse_map(projected, x, y, (2, 2))
                    error = (np.column_stack((u, v)) - uv[inside]) @ edges
                    self.assertGreater(visible.mean(), .95)
                    self.assertLess(np.median(np.linalg.norm(error, axis=1)), 2.)

    def test_rendered_ink_returns_to_same_curved_patch(self):
        # Render a known skin texture on the curved patch. Add a deliberate
        # 10 px error only to the estimated head, alternating sides on return.
        rng = np.random.default_rng(88)
        tracker = SkinTracker()
        texture = filter_texture(self.asset, 90)
        patch = replace(self.surface, texture=np.eye(2))
        skin = cv2.GaussianBlur(rng.normal(140, 15, (200, 200)).astype('float32'), (5, 5), .95)
        x = np.arange(320, dtype=np.float32)[None, :]
        y = np.arange(320, dtype=np.float32)[:, None]
        errors = []

        def centroid(frame, projected, face):
            output = frame.copy()
            composite(output, texture, self.surface, projected, .85, face)
            ink = (frame.astype('float32') - output).sum(axis=2)
            moments = cv2.moments(ink)
            self.assertGreater(moments['m00'], 0.)
            return np.array([moments['m10'], moments['m01']]) / moments['m00']

        for i in range(170):
            turn, phase = divmod(i - 10, 40)
            side = 0 if turn < 0 else (1 if turn % 2 == 0 else -1)
            yaw = side * 45 * np.sin(min(1., phase/34) * np.pi)
            # Return facing the camera at a different place on the screen.
            face = self.rotate(yaw) + [30*np.sin(i/19)-74, -12*np.sin(i/7)-19, 0]
            truth = self.project(face)[0]
            u, v, _ = patch.inverse_map(truth, x, y, skin.shape)
            pixels = cv2.remap(skin, u, v, cv2.INTER_LINEAR, borderValue=140)
            pixels += rng.normal(0, 1.8, pixels.shape)
            frame = cv2.cvtColor(pixels.astype(np.uint8), cv2.COLOR_GRAY2BGR)
            estimate = face
            if side:
                rotation = cv2.Rodrigues(np.radians(rng.normal(0, .3, 3)))[0]
                pivot = np.r_[truth.center, 0.]
                estimate = (face-pivot) @ rotation * (1+rng.normal(0, .004)) + pivot
                estimate[:, 0] += side * 10 * min(phase/15, 1.)
            fit = rigid_fit(self.face, estimate)
            pose = projection(self.surface, self.face, estimate, fit)[0]
            aligned = tracker.refine(frame, self.surface, pose, fit[0], i/60)
            if side and phase >= 34:
                actual = centroid(frame, aligned, estimate)
                errors.append(np.linalg.norm(actual - centroid(frame, truth, face)))
        self.assertEqual(len(errors), 24)
        self.assertLess(np.percentile(errors, 95), 1., errors)

    def test_far_side_occludes_and_near_side_stays_visible(self):
        texture = filter_texture(self.asset, 90)
        def ink(angle):
            frame = np.full((480, 640, 3), 180, np.uint8)
            points = self.rotate(angle)
            projected, alpha, _ = self.project(points)
            composite(frame, texture, self.surface, projected, alpha, points)
            return (180 - frame).sum()

        frontal = ink(0)
        self.assertGreater(frontal, 0)
        self.assertGreater(ink(60), .5 * frontal)
        self.assertGreater(ink(-40), 0)
        self.assertLess(ink(-40), .6 * frontal)
        self.assertEqual(ink(-60), 0)

    def test_visible_temple_survives_profile_on_either_side(self):
        texture = filter_texture(self.asset, 90)
        for direction in (-1, 1):
            surface = make_decal(self.face, self.asset.shape, direction*self.placement[0],
                                 *self.placement[1:])
            for degrees in (75, 82, 86, 89, 90):
                face = self.rotate(direction*degrees)
                fit = rigid_fit(self.face, face)
                pose, alpha, _ = projection(surface, self.face, face, fit, (90., 12.))
                self.assertGreater(alpha, .95, (direction, degrees))
                image = np.full((480, 640, 3), 160, np.uint8)
                coverage = composite(image, texture, surface, pose, alpha, face)
                self.assertGreater(coverage, .85)
                self.assertGreater(np.count_nonzero(image != 160), 300)
            # Even a well-formed fit cannot keep drawing behind the head.
            face = self.rotate(direction*108)
            fit = rigid_fit(self.face, face)
            self.assertEqual(projection(surface, self.face, face, fit)[1], 0.)

    def test_top_of_cross_survives_skin_alignment_above_short_oval(self):
        # Move the upper landmark arc down to simulate a low detected hairline.
        from pose3d import UPPER
        from skin import _correct
        ref = self.face.copy()
        ref[UPPER, 1] += 10.
        texture = filter_texture(self.asset, 90)
        # Isolate the very top of the actual PNG. Overall coverage can stay
        # above 95 percent even when the cross has disappeared.
        texture[len(texture)//14:] = 0.
        surface = make_decal(ref, self.asset.shape, *self.placement)
        for yaw in (0., 35., 70.):
            rotation = cv2.Rodrigues(np.radians([0., yaw, 0.]))[0]
            points = (ref - self.pivot) @ rotation + self.pivot
            fit = rigid_fit(ref, points)
            pose, alpha, _ = projection(surface, ref, points, fit)
            tangent = pose.basis[:2] + np.outer(surface.slope, pose.basis[2])
            pose = _correct(surface, pose, tangent, np.array([0., -6.]), np.zeros((2, 2)))
            image = np.full((480, 640, 3), 160, np.uint8)
            coverage = composite(image, texture, surface, pose, alpha, points)
            self.assertGreater(coverage, .98)
            self.assertGreater(np.count_nonzero(image != 160), 30)

    def test_depth_noise_keeps_a_good_screen_fit_but_rejects_bad_geometry(self):
        face = self.rotate(40)
        face[:, 2] += np.where(np.arange(len(face)) % 2, 21., -21.)
        self.assertGreater(self.project(face)[1], .8)
        face[:, 0] += np.where(np.arange(len(face)) % 2, 70., -70.)
        self.assertIsNone(rigid_fit(self.face, face))

    def test_near_side_stays_visible_with_noisy_depth_and_downward_tilt(self):
        rotation = cv2.Rodrigues(np.array([-.35, 0., 0.]))[0]
        face = (self.rotate(60) - self.pivot) @ rotation + self.pivot
        # A depth error that is modest relative to the whole head can be large
        # compared with the distance between the foreshortened eye corners.
        face[:, 2] += np.where(np.arange(len(face)) % 2, 12., -12.)
        projected, alpha, _ = self.project(face)
        self.assertIsNotNone(projected)
        self.assertGreater(alpha, .85)
        frame = np.full((480, 640, 3), 180, np.uint8)
        coverage = composite(frame, self.asset, self.surface, projected, alpha, face)
        self.assertGreater(coverage, .6)
        self.assertGreater(np.count_nonzero(frame != 180), 100)

    def test_flat_option_keeps_size(self):
        projected, _, _ = self.project(self.rotate(40), curved=False)
        np.testing.assert_allclose(projected.basis.T @ projected.basis,
                                   np.eye(2) * 200**2, atol=.001)

    def test_downward_glance_preserves_visible_ink_until_terminal_angle(self):
        texture = filter_texture(self.asset, 90)
        for yaw in (0, 35):
            values = []
            for down in range(40, 91, 2):
                rotation = cv2.Rodrigues(np.radians([-float(down), 0., 0.]))[0]
                face = (self.rotate(yaw) - self.pivot) @ rotation + self.pivot
                pose, alpha, _ = projection(self.surface, self.face, face,
                                             rigid_fit(self.face, face), (yaw, down))
                frame = np.full((480, 640, 3), 180, np.uint8)
                composite(frame, texture, self.surface, pose, alpha, face)
                values.append(float((180-frame).sum()))
            self.assertGreater(min(values[:18]), .45 * values[0])
            self.assertLess(max(abs(np.diff(values))), .20 * values[0])
            self.assertEqual(values[-1], 0.)
        self.assertEqual(self.project(self.rotate(60, 0))[1], 0.)

    def test_skin_blend_preserves_grain_and_softens_the_edge(self):
        pose = self.project(self.face)[0]
        # A uniform stripe isolates the ink blend from PNG details.
        texture = np.zeros((90, 44, 4), np.float32)
        texture[:, 10:34, 3] = 1.
        frame = np.full((480, 640, 3), 140, np.uint8)
        frame[:, 1::2] += 10
        original = frame.copy()
        composite(frame, texture, self.surface, pose, .85, self.face)
        x, y = np.rint(pose.center).astype(int)
        self.assertGreater(int(frame[y, x+1, 0])-int(frame[y, x, 0]), 6)
        absorption = original[y, :, 0] - frame[y, :, 0]
        self.assertGreater(absorption.max(), 50)
        self.assertLess(np.abs(np.diff(absorption.astype(float))).max(), 50)
        np.testing.assert_array_equal(frame[:80], original[:80])

    def test_speed_of_turn_between_inferences(self):
        # Isolate the rigid fit by supplying exact forward/backward flow.
        image = np.zeros((432, 768), np.uint8)
        def observations(face):
            return np.float32(face[FLOW_ANCHORS, :2] * .4), np.ones(len(FLOW_ANCHORS)), None

        for angle in (-10, -5, 5, 10):
            moved = self.rotate(angle)
            with patch.object(cv2, "calcOpticalFlowPyrLK",
                              side_effect=[observations(moved), observations(self.face)]):
                estimate = motion_bridge(image, image, self.face, 1920, 1080)
            self.assertIsNotNone(estimate)
            expected = self.project(moved)[0].center
            self.assertLess(np.linalg.norm(self.project(estimate)[0].center - expected), .5)

    def test_brief_loss_keeps_opacity_and_long_loss_clears(self):
        state = Temporal()
        for i in range(60):
            state.update(1., i / 60, 1 / 60)
        self.assertTrue(state.hold_frame(1.))
        self.assertGreater(state.update(1., 61/60, 2/60), .99)
        self.assertFalse(state.hold_frame(1.1))
        self.assertEqual(state.alpha, 0.)
        self.assertLess(state.update(1., 2., .9), .4)


if __name__ == '__main__':
    unittest.main()
