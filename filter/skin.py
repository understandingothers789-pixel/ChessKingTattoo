"""Register small patches of unpainted skin in calibrated forehead coordinates."""
import math
from pathlib import Path

import cv2
import numpy as np

from forehead import Projection
from pose3d import fade

# The center 64 samples cover 40% of the neutral outer-eye distance.
SIZE = 96
DENSITY = 160.
SEARCH = 8
RADIUS = 15
CENTERS = ((48, 48), (26, 26), (70, 26), (26, 70), (70, 70))
PROFILE = Path.home() / ".ChessKingTattoo" / "forehead.npz"


def _peak(a, b, c):
    curvature = a - 2*b + c
    return .5 * (a-c) / curvature if curvature < -1e-5 else 0.


def displacement(reference, current):
    """Require independent regions to agree on a unique subpixel displacement."""
    votes = []
    for x, y in CENTERS:
        r = RADIUS
        patch = reference[y-r:y+r, x-r:x+r]
        r += SEARCH
        tile = current[y-r:y+r, x-r:x+r]
        if cv2.meanStdDev(patch)[1][0, 0] < 1.2:
            continue
        scores = cv2.matchTemplate(tile, patch, cv2.TM_CCOEFF_NORMED)
        _, peak, _, (i, j) = cv2.minMaxLoc(scores)
        if peak < .58 or min(i, j) == 0 or max(i, j) == SEARCH*2:
            continue
        dx = _peak(*scores[j, i-1:i+2])
        dy = _peak(*scores[j-1:j+2, i])
        scores[max(0, j-2):j+3, max(0, i-2):i+3] = -1
        if peak - scores.max() > .065:
            votes.append((i + dx - SEARCH, j + dy - SEARCH))
    if len(votes) < 3:
        return None
    votes = np.asarray(votes)
    distances = np.linalg.norm(votes[:, None] - votes, axis=2)
    groups = distances <= 1.6
    group = groups[np.argmax(groups.sum(axis=1))]
    if group.sum() < 3:
        return None
    return votes[group].mean(axis=0)


def _extract(frame, grid, projected):
    # Sample only the local region directly from the full-resolution frame.
    matrix = np.vstack((projected.basis, projected.center)).T.astype(np.float32)
    coords = cv2.transform(grid.reshape(SIZE, SIZE, 3), matrix)
    h, w = frame.shape[:2]
    if coords.min() < 0 or coords[..., 0].max() >= w-1 or coords[..., 1].max() >= h-1:
        return None
    tile = cv2.remap(frame, coords, None, cv2.INTER_LINEAR)
    gray = cv2.cvtColor(tile, cv2.COLOR_BGR2GRAY).astype(np.float32)
    # Remove broad illumination gradients and suppress single-pixel sensor noise.
    return cv2.GaussianBlur(gray, (5, 5), .85) - cv2.GaussianBlur(gray, (15, 15), 3.)


class SkinTracker:
    """Small view library anchored to one location, independent of the artwork."""

    def __init__(self):
        self.reset()

    def reset(self, location=None):
        self.location = location
        self.views = {}
        self.pending = []
        self.pending_key = None
        self.surface = None
        self.status = 'Face forward to learn skin'
        self.clear_motion()

    def clear_motion(self):
        self.last = self.last_match = None
        self.offset = np.zeros(2)
        self.pending.clear()

    def save(self, path=PROFILE):
        if (0, 0) not in self.views:
            raise ValueError('Face forward until the first skin view is ready.')
        path.parent.mkdir(exist_ok=True, parents=True)
        tmp = path.with_suffix('.tmp')
        with tmp.open('wb') as stream:
            np.savez_compressed(stream, location=self.location, keys=list(self.views),
                                patches=list(self.views.values()))
        tmp.replace(path)

    def load(self, location, path=PROFILE):
        with np.load(path, allow_pickle=False) as data:
            saved, keys, patches = data['location'], data['keys'], data['patches']
        if (saved.shape != (2,) or saved.dtype.kind not in 'fiu' or
                not np.allclose(saved, location, atol=.001)):
            raise ValueError('Restore the saved horizontal and vertical offsets and mirror setting first.')
        if (keys.ndim != 2 or keys.shape[1] != 2 or not 1 <= len(keys) <= 25 or
                keys.dtype.kind not in 'iu' or np.any(keys < -2) or np.any(keys > 2) or
                patches.shape != (len(keys), SIZE, SIZE) or patches.dtype != np.float32 or
                not np.isfinite(patches).all() or not np.isfinite(keys).all()):
            raise ValueError('Invalid skin profile.')
        views = dict(zip(map(tuple, keys), patches))
        if (0, 0) not in views or len(views) != len(keys):
            raise ValueError('Missing frontal view or duplicate skin views.')
        self.reset(location)
        self.views = views

    def _learn(self, key, patch, shift):
        # Align a new view to an established one before saving it. Never
        # overwrite the frontal anchor with a running average that can drift.
        if key != self.pending_key:
            self.pending.clear()
            self.pending_key = key
        if key == (0, 0) and self.pending:
            # A single sharp frame can correlate with its own four-frame
            # average even when all the preceding images were blank.
            shift = displacement(self.pending[0], patch)
            if shift is None or np.linalg.norm(shift) > 2.:
                self.pending.clear()
                shift = np.zeros(2)
        aligned = cv2.getRectSubPix(patch, (SIZE, SIZE), tuple((SIZE-1)/2 + shift))
        self.pending.append(aligned)
        if len(self.pending) == 4:
            candidate = np.mean(self.pending, axis=0)
            self.pending.clear()
            if displacement(candidate, aligned) is not None:
                self.views[key] = candidate

    def refine(self, frame, surface, projected, rotation, now, learn=True):
        if self.surface is not surface:
            axis = (np.arange(SIZE) - (SIZE-1)/2) / DENSITY
            xy = np.stack(np.meshgrid(axis, axis), axis=-1).reshape(-1, 2)
            depth = (xy*xy) @ surface.curvature + xy @ surface.slope
            self.grid = np.column_stack((xy, depth)).astype(np.float32)
            self.surface = surface
            self.clear_motion()
        if self.last is not None and now - self.last > .15:
            self.clear_motion()
        dt = .016 if self.last is None else max(.001, now - self.last)
        self.last = now
        nx, ny, nz = -rotation[2]
        yaw = math.degrees(math.atan2(nx, -nz))
        pitch = math.degrees(math.atan2(ny, math.hypot(nx, nz)))
        view = np.array([yaw/16., pitch/14.])
        key = tuple(np.rint(view).astype(int))
        tangent = projected.basis[:2] + np.outer(surface.slope, projected.basis[2])
        unit = np.linalg.norm(projected.basis) / math.sqrt(2)
        facing = np.linalg.det(tangent) / max(1., unit**2)
        patch = _extract(frame, self.grid, projected) if facing > .38 and unit >= 55 else None
        match = None
        if patch is not None:
            nearest = sorted(self.views, key=lambda k: np.linalg.norm(view-k))
            for k in nearest[:2]:
                if np.linalg.norm(view-k) > 1.65:
                    break
                match = displacement(self.views[k], patch)
                if match is not None:
                    break
        if match is not None:
            self.last_match = now
            # Limit correction to 4% of neutral eye span. The pose already
            # carries large motions, so only the registration error is filtered.
            target = match * min(1., .04*DENSITY / max(.001, np.linalg.norm(match)))
            # Resist noise below a fraction of a pixel, but let motion through.
            change = np.linalg.norm(target - self.offset)
            tau = .012 + .05 * max(0., 1. - change/.22)
            self.offset += (target-self.offset) * (1 - math.exp(-dt/tau))
            self.status = 'Skin locked'
        else:
            # The offset is in skin coordinates. Carry it with the live pose
            # through brief texture misses, then ease back to the face model.
            if self.last_match is not None:
                age = now - self.last_match
                remaining = fade(age, .050, .210)
                self.offset *= remaining / max(1e-8, fade(age-dt, .050, .210))
            self.status = 'Pose only' if self.views else 'Face forward to learn skin'
        frontal = not self.views and np.linalg.norm(view) < .4
        if (learn and patch is not None and key not in self.views and max(map(abs, key)) <= 2
                and (frontal or match is not None)):
            self._learn(key, patch, np.zeros(2) if frontal else match)
        else:
            self.pending.clear()
        correction = self.offset @ tangent / DENSITY
        return Projection(projected.center + correction, projected.basis,
                          projected.samples + correction, projected.outline)
