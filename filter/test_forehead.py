"""Exercise the real preset against the reference face bundled with the model."""
import unittest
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
