"""A calibrated quadratic forehead patch, in units of outer-eye distance."""
from dataclasses import dataclass

import cv2
import numpy as np

from pose3d import FOREHEAD, UPPER, reference_quad, span


@dataclass
class Projection:
    center: np.ndarray
    basis: np.ndarray
    samples: np.ndarray
    outline: np.ndarray


@dataclass
class Forehead:
    center: np.ndarray
    axes: np.ndarray
    curvature: np.ndarray
    slope: np.ndarray
    texture: np.ndarray
    samples: np.ndarray
    outline: np.ndarray
    weights: np.ndarray

    def project(self, fit, reference, points, curved):
        rotation, scale, shift, _ = fit
        center = (scale * self.center @ rotation + shift)[:2]
        # Correct coherent local deviations, limiting the effect of a moving brow.
        prediction = (scale * reference[FOREHEAD] @ rotation + shift)[:, :2]
        residual = points[FOREHEAD, :2] - prediction
        limit = max(2., span(points) * .045)
        residual /= np.maximum(1., np.linalg.norm(residual, axis=1) / limit)[:, None]
        center += .65 * (self.weights @ residual)
        basis = (scale * self.axes @ rotation)[:, :2]
        outline = self.outline @ basis + center
        if not curved:
            # Preserve the flat, constant-size option and its in-plane roll.
            u, _, vt = np.linalg.svd(basis[:2])
            basis[:2] = (u @ vt) * np.linalg.norm(self.axes[0]) * scale
            basis[2] = 0.
        return Projection(center, basis, self.samples @ basis + center, outline)

    def inverse_map(self, projected, x, y, shape):
        """Intersect camera rays with the patch and keep the front-facing root."""
        origin = projected.center
        basis = projected.basis
        normal = np.cross(basis[:, 0], basis[:, 1])
        length = np.linalg.norm(normal)
        if length < 1e-6:
            return None
        ray = normal / length
        # A point on each ray has local coordinates (u,v,z) + t*ray.
        inv = np.linalg.pinv(basis)
        dx, dy = x - np.float32(origin[0]), y - np.float32(origin[1])
        u, v, z = (dx * i + dy * j for i, j in inv.T.astype(np.float32))
        a, b = self.curvature.astype(np.float32)
        p, q = self.slope.astype(np.float32)
        rx, ry, rz = ray.astype(np.float32)
        # A*t^2 - B*t + C = 0. The smaller root faces the camera.
        A = a*rx*rx + b*ry*ry
        B = rz - (2*a*u + p)*rx - (2*b*v + q)*ry
        C = u*(a*u + p) + v*(b*v + q) - z
        facing = np.sqrt(np.maximum(B*B - 4*A*C, 0.))
        if A < 1e-7:
            if rz <= 0:
                return None
            t = C / np.maximum(B, 1e-6)
        else:
            # Avoid cancellation when the face is nearly frontal.
            t = np.where(B >= 0, 2*C / np.maximum(B + facing, 1e-6),
                         (B - facing) / (2*A))
        u += t*rx
        v += t*ry
        # The derivative vanishes at the silhouette. Feather the turning edge.
        visibility = np.clip((facing - .025) / .16, 0., 1.)
        h, w = shape[:2]
        tx, ty = self.texture.astype(np.float32)
        map_x = (u*tx[0] + v*tx[1] + .5) * (w-1)
        map_y = (u*ty[0] + v*ty[1] + .5) * (h-1)
        return map_x, map_y, visibility


def make_decal(ref, shape, x, y, size, angle):
    quad = reference_quad(ref[:, :2], shape, x, y, size, angle)
    unit = span(ref)
    if quad is None or unit < 15 or not np.isfinite(ref[FOREHEAD]).all():
        return None
    horizontal = (ref[263, :2] - ref[33, :2]) / unit
    if horizontal[0] < 0:
        horizontal = -horizontal
    axes = np.eye(3)
    axes[:2, :2] = [horizontal, [-horizontal[1], horizontal[0]]]
    midpoint = ref[[33, 263], :2].mean(0)
    center = quad.mean(0)
    local = axes[:2, :2].T / unit
    cx, cy = (center - midpoint) @ local
    u, v = ((ref[FOREHEAD, :2] - midpoint) @ local).T
    z = ref[FOREHEAD, 2] / unit
    # Regularize curvature where the tattoo extends beyond measured skin.
    # Fit around the nearest supported region, even for extreme slider offsets.
    dist2 = (u - np.clip(cx, -.65, .65))**2 + (v - np.clip(cy, -.65, -.25))**2
    weights = np.exp(-dist2 / .31**2)
    design = np.column_stack((u*u, v*v, u, v, np.ones_like(u)))
    penalty = np.diag([.004, .004, .0001, .0001, 0.])
    prior = np.array([.7, .3, 0., 0., 0.])
    coeff = np.linalg.solve(design.T @ (weights[:, None]*design) + penalty,
                            design.T @ (weights*z) + penalty @ prior)
    curvature = np.clip(coeff[:2], [.15, .04], [1.4, .95])
    slope = np.clip(2 * curvature * [cx, cy] + coeff[2:4], -1.45, 1.45)
    xy = np.column_stack((u-cx, v-cy))
    weights /= weights.sum()
    depth = weights @ (z - (xy*xy) @ curvature - xy @ slope)
    corners = (quad - center) @ local
    edges = corners[[1, 3]] - corners[0]
    texture = np.linalg.inv(edges).T
    # Bound the projected ROI with interior samples too, because its extrema
    # can lie between corners near a grazing angle.
    grid = np.linspace(0, 1, 9)
    uv = np.stack(np.meshgrid(grid, grid), axis=-1).reshape(-1, 2)
    patch = corners[0] + uv @ edges
    samples = np.column_stack((patch, (patch * patch) @ curvature + patch @ slope))
    # Extend the measured upper arc in head space so it rotates with the skin.
    arc = (ref[UPPER, :2] - midpoint) @ local
    # MediaPipe's upper oval can sit below the cross, especially after a
    # skin correction. Allow room above the brows for the calibrated art
    # and its bounded correction, tapering to zero at the temples.
    extension = .48 * np.maximum(0., 1. - (arc[:, 0] / .96)**2)
    arc_z = ref[UPPER, 2] / unit - depth
    arc_z += extension * (curvature[1] * (extension - 2*arc[:, 1]) - coeff[3])
    arc[:, 1] -= extension
    outline = np.column_stack((arc - [cx, cy], arc_z))
    return Forehead(np.r_[center, depth*unit], axes*unit, curvature, slope,
                    texture, samples, outline, weights)
