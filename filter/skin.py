"""Register small patches of unpainted skin in calibrated forehead coordinates."""
import math
from pathlib import Path
from tokenize import TokenError
from zipfile import BadZipFile
import zlib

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
# Yaw steps are 16 degrees, pitch steps 14. The forehead can be clearly
# visible long after the eyes have turned down toward the board.
VIEW_MIN = (-3, -2)
VIEW_MAX = (3, 5)


def _peak(a, b, c):
    curvature = a - 2*b + c
    return .5 * (a-c) / curvature if curvature < -1e-5 else 0.


def displacement(reference, current, *, strict=False):
    """Require independent regions to agree on a unique subpixel displacement."""
    votes = []
    for x, y in CENTERS:
        r = RADIUS
        patch = reference[y-r:y+r, x-r:x+r]
        r += SEARCH
        tile = current[y-r:y+r, x-r:x+r]
        if cv2.meanStdDev(patch)[1][0, 0] < (1.2 if strict else .50):
            continue
        scores = cv2.matchTemplate(tile, patch, cv2.TM_CCOEFF_NORMED)
        _, peak, _, (i, j) = cv2.minMaxLoc(scores)
        if peak < (.70 if strict else .58) or min(i, j) == 0 or max(i, j) == SEARCH*2:
            continue
        dx = _peak(*scores[j, i-1:i+2])
        dy = _peak(*scores[j-1:j+2, i])
        scores[max(0, j-2):j+3, max(0, i-2):i+3] = -1
        if peak - scores.max() > .065:
            votes.append((i + dx - SEARCH, j + dy - SEARCH))
    required = 4 if strict else 3
    if len(votes) < required:
        return None
    votes = np.asarray(votes)
    distances = np.linalg.norm(votes[:, None] - votes, axis=2)
    groups = distances <= 1.6
    group = groups[np.argmax(groups.sum(axis=1))]
    if group.sum() < required:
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


def _soft(patch):
    """Suppress camera grain and balance local contrast across the temple."""
    smooth = cv2.GaussianBlur(patch, (7, 7), 1.15)
    power = cv2.boxFilter(smooth*smooth, -1, (17, 17))
    return smooth / np.sqrt(power + .16)


class FrontalAnchor:
    """Register a fixed skin view with the current surface patch."""

    def __init__(self, reference, soft=False):
        self.soft = soft
        if soft:
            reference = _soft(reference)
        # Leave a 16-sample margin for recovering after a bad pose estimate.
        # Clip very strong edges so hair or a moving eyebrow cannot dominate.
        self.limit = max(2., 3. * float(np.median(np.abs(reference))) * 1.48)
        patch = np.clip(reference, -self.limit, self.limit)
        self.template = patch[16:80, 16:80].copy()
        self.norm = cv2.norm(self.template)
        # Lucas-Kanade with fixed gradients. The template is immutable, so
        # the six gradient images and the least-squares solve can be cached.
        x, y = np.meshgrid(np.arange(64, dtype=np.float32) - 31.5,
                           np.arange(64, dtype=np.float32) - 31.5)
        gx = cv2.Scharr(patch, -1, 1, 0, scale=1/32)[16:80, 16:80]
        gy = cv2.Scharr(patch, -1, 0, 1, scale=1/32)[16:80, 16:80]
        jac = np.stack([gx, gy, gx*x, gy*x, gx*y, gy*y]).reshape(6, -1)
        gram = jac @ jac.T
        # The grain-suppressed pass has less detail to constrain a change
        # of shape. Prefer translation unless the texture supports a warp.
        shape_penalty = 65. if soft else 12.
        prior = np.diag([.02, .02] + [shape_penalty]*4) * max(1., gram[0,0]+gram[1,1])
        self.solve = np.linalg.solve(gram + prior, jac).astype(np.float32)

    def register(self, patch):
        if self.soft:
            patch = _soft(patch)
        current = np.clip(patch, -self.limit, self.limit)
        scores = cv2.matchTemplate(current, self.template, cv2.TM_CCOEFF_NORMED)
        _, peak, _, (i, j) = cv2.minMaxLoc(scores)
        if peak < (.38 if self.soft else .48) or min(i, j) == 0 or max(i, j) == 32:
            return None
        shift = np.array([i-16 + _peak(*scores[j, i-1:i+2]),
                          j-16 + _peak(*scores[j-1:j+2, i])])
        scores[max(0, j-3):j+4, max(0, i-3):i+4] = -1
        if peak - scores.max() < .10 or np.linalg.norm(shift) > 14.:
            return None
        linear = np.eye(2)
        for _ in range(4):
            # Map template samples into the live normalized patch.
            warp = np.column_stack((linear.T, 47.5 + shift - 31.5*linear.sum(0)))
            aligned = cv2.warpAffine(current, warp, (64, 64),
                                     flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP)
            aligned *= self.norm / max(1e-6, cv2.norm(aligned))
            step = self.solve @ (self.template - aligned).ravel()
            shift += step[:2]
            linear += step[2:].reshape(2, 2)
            if np.linalg.norm(step[:2]) + 32*np.linalg.norm(step[2:]) < .012:
                break
        if (np.linalg.norm(linear - np.eye(2)) > .085 or np.linalg.norm(shift) > 14.
                or np.linalg.norm(step[:2]) > .2):
            return None
        # Three quadrants must agree. A single feature or edge is insufficient.
        def quadrants(image):
            return image.reshape(2, 32, 2, 32).transpose(0, 2, 1, 3).reshape(4, -1)
        a, b = quadrants(self.template), quadrants(aligned)
        energy = np.sqrt((a*a).sum(1) * (b*b).sum(1))
        quality = (a*b).sum(1) / np.maximum(energy, 1e-6)
        threshold = .40 if self.soft else .55
        if (quality > threshold).sum() < 3 or quality.mean() < threshold + .03:
            return None
        return shift, linear - np.eye(2), float(quality.mean())

    def residual(self, patch):
        """Check the corrected surface against fresh camera samples."""
        if self.soft:
            patch = _soft(patch)
        aligned = np.clip(patch[16:80, 16:80], -self.limit, self.limit)
        aligned *= self.norm / max(1e-6, cv2.norm(aligned))
        error = self.template - aligned
        step = self.solve @ error.ravel()
        if (cv2.norm(error) > (1.07 if self.soft else .92)*self.norm or np.linalg.norm(step[:2]) > .60
                or np.linalg.norm(step[2:]) > .025):
            return None
        return step[:2], step[2:].reshape(2, 2)


def _correct(surface, projected, tangent, offset, deformation):
    """Shift on the quadratic surface and update its tangent at the new point."""
    uv = offset / DENSITY
    center = projected.center + uv @ tangent + ((uv*uv) @ surface.curvature)*projected.basis[2]
    basis = projected.basis.copy()
    basis[:2] += deformation @ tangent + np.outer(2*surface.curvature*uv, basis[2])
    return Projection(center, basis, surface.samples @ basis + center, projected.outline)


def _steady(surface, previous, current, quality, dt):
    """Stabilize the corrected center and shape independently in camera pixels."""
    noise = fade(quality, .48, .93)
    travel = np.linalg.norm(current.center - previous.center)
    change = surface.samples @ (current.basis - previous.basis)
    edge = np.linalg.norm(change, axis=1).max()
    # Subpixel noise around a fixed patch should settle. A pan should
    # release position immediately without shaking the cross or base.
    pos_tau = (.045 + .015*noise) * fade(travel, .04, .12 + .37*noise)
    still = fade(travel, .18, .65)
    shape_tau = (.03 + .09*noise) * fade(edge, .07, .32 + .93*noise)
    shape_tau *= .12 + 1.28*still
    pos_weight = math.exp(-dt / pos_tau) if pos_tau else 0.
    shape_weight = math.exp(-dt / shape_tau) if shape_tau else 0.
    center = current.center + pos_weight * (previous.center - current.center)
    basis = current.basis + shape_weight * (previous.basis - current.basis)
    return Projection(center, basis, surface.samples @ basis + center, current.outline)


class SkinTracker:
    """Small view library anchored to one location, independent of the artwork."""

    def __init__(self):
        self.reset()

    def reset(self, location=None):
        self.location = location
        self.views = {}
        self.frontal = None
        self.side_anchors = {}
        self.soft_anchors = {}
        self.pending = []
        self.pending_key = None
        self.surface = None
        self.status = 'Face forward to learn skin'
        self.clear_motion()

    def clear_motion(self):
        self.last = self.last_match = None
        self.guard = self.active_view = None
        self.previous_pose = None
        self.front_locked = False
        self.confirmed = False
        self.offset = np.zeros(2)
        self.deformation = np.zeros((2, 2))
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
        try:
            with np.load(path, allow_pickle=False) as data:
                saved, keys, patches = data['location'], data['keys'], data['patches']
        except (KeyError, TypeError, ValueError, EOFError, BadZipFile, zlib.error,
                TokenError, SyntaxError, RuntimeError) as error:
            raise ValueError('Damaged skin profile. Recalibrate and save a new profile.') from error
        if (saved.shape != (2,) or saved.dtype.kind not in 'fiu' or
                not np.allclose(saved, location, atol=.001)):
            raise ValueError('Restore the saved horizontal and vertical offsets and mirror setting first.')
        if (keys.ndim != 2 or keys.shape[1] != 2 or not 1 <= len(keys) <= 56 or
                keys.dtype.kind not in 'iu' or np.any(keys < VIEW_MIN) or np.any(keys > VIEW_MAX) or
                patches.shape != (len(keys), SIZE, SIZE) or patches.dtype != np.float32 or
                not np.isfinite(patches).all() or np.any(np.abs(patches) > 255)):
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
            if shift is None:
                result = FrontalAnchor(self.pending[0], soft=True).register(patch)
                if result is not None:
                    shift = result[0]
            if shift is None or np.linalg.norm(shift) > 2.:
                self.pending.clear()
                shift = np.zeros(2)
        aligned = cv2.getRectSubPix(patch, (SIZE, SIZE), tuple((SIZE-1)/2 + shift))
        self.pending.append(aligned)
        if len(self.pending) == 4:
            candidate = np.mean(self.pending, axis=0)
            self.pending.clear()
            if (displacement(candidate, aligned) is not None or
                    (key == (0, 0) and FrontalAnchor(candidate, soft=True).register(aligned) is not None)):
                self.views[key] = candidate

    def _register(self, frame, surface, projected, tangent, patch, view, facing):
        # Always try the immutable calibration first, even far from frontal.
        # At a grazing angle the same skin can become severely compressed.
        # There we require a verified full fit and avoid learning new views.
        def fit(anchor):
            result = anchor.register(patch)
            if result is None:
                return None
            shift, deformation, quality = result
            corrected = _correct(surface, projected, tangent, shift, deformation)
            check = _extract(frame, self.grid, corrected)
            if check is None:
                return None
            residual = anchor.residual(check)
            if residual is None:
                return None
            delta, strain = residual
            shift += delta
            deformation += strain
            if np.linalg.norm(shift) > 14. or np.linalg.norm(deformation) > .085:
                return None
            return shift, deformation, quality, check

        if self.frontal is None:
            self.frontal = FrontalAnchor(self.views[0, 0])
        direct = fit(self.frontal)
        if direct is not None:
            self.active_view = (0, 0)
            return direct, None

        # Hysteresis avoids switching side templates back and forth at a bin edge.
        distances = {k: math.hypot(view[0]-k[0], view[1]-k[1]) for k in self.views}
        nearest = sorted(distances, key=lambda k: distances[k] - .22*(k == self.active_view))
        nearby = [k for k in nearest if distances[k] <= 1.65][:2]
        for k in nearby:
            if k == (0, 0):
                continue
            if k not in self.side_anchors:
                self.side_anchors[k] = FrontalAnchor(self.views[k])
            direct = fit(self.side_anchors[k])
            if direct is not None:
                self.active_view = k
                return direct, None
        if facing > .38:
            for k in dict.fromkeys([(0, 0), *nearby]):
                if k not in self.soft_anchors:
                    self.soft_anchors[k] = FrontalAnchor(self.views[k], soft=True)
                direct = fit(self.soft_anchors[k])
                if direct is not None:
                    self.active_view = k
                    return direct, None
            for k in nearby:
                shift = displacement(self.views[k], patch)
                if shift is not None:
                    self.active_view = k
                    return None, shift
        return None, None

    def refine(self, frame, surface, projected, rotation, now, learn=True, recovering=False):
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
        patch = _extract(frame, self.grid, projected) if facing > .25 and unit >= 55 else None
        self.confirmed = False
        match = None
        direct = None
        view_distance = np.linalg.norm(view)
        if patch is not None:
            if self.views:
                direct, match = self._register(frame, surface, projected, tangent, patch, view, facing)
                if direct is not None:
                    match, deformation, quality, check = direct
            if recovering and self.guard is not None and facing > .38:
                # Freeze the reference from before the detection gap.
                # Successive optical-flow estimates cannot validate each other.
                stamp, anchor, anchor_shift = self.guard
                if 0 < now - stamp <= .9:
                    delta = displacement(anchor, patch, strict=True)
                    if delta is not None and np.linalg.norm(delta) <= 5.:
                        self.confirmed = True
                        if match is None:
                            match = anchor_shift + delta
        self.front_locked = direct is not None and self.active_view == (0, 0) and view_distance < 1.30
        if direct is not None:
            self.last_match = now
            # A real pan or roll moves both the model and the skin. Dampen
            # small changes to their relative alignment in that case only.
            # If the model jumps under steady skin, cancel it immediately.
            weight = 0.
            if self.previous_pose is not None:
                measured = _correct(surface, projected, tangent, match, deformation)
                travel = np.linalg.norm(measured.center - self.previous_pose.center)
                moving = 1 - fade(travel, .30, .85)
                consistent = fade(np.linalg.norm(match-self.offset), .7, 2.)
                tau = .003 + .023 * fade(quality, .60, .90)
                weight = moving * consistent * math.exp(-dt / tau)
            self.offset = match + weight * (self.offset - match)
            self.deformation = deformation + weight * (self.deformation - deformation)
            self.status = 'Skin locked'
        elif match is not None:
            self.last_match = now
            # Limit correction to 4% of neutral eye span. The pose already
            # carries large motions, so only the registration error is filtered.
            target = match * min(1., .04*DENSITY / max(.001, np.linalg.norm(match)))
            # Resist noise below a fraction of a pixel, but let motion through.
            change = np.linalg.norm(target - self.offset)
            # A coherent correction often cancels pose noise on this very
            # frame. Delaying it leaves a visible copy of that noise in the ink.
            tau = .012 + .040 * max(0., 1. - change/.16)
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
        if direct is None:
            self.deformation *= math.exp(-dt/.044)
        frontal = not self.views and view_distance < .4
        can_learn = learn and not recovering and patch is not None and facing > .38
        if can_learn:
            self.guard = (now, patch, self.offset.copy())
        if (can_learn and key not in self.views
                and VIEW_MIN[0] <= key[0] <= VIEW_MAX[0] and VIEW_MIN[1] <= key[1] <= VIEW_MAX[1]
                and (frontal or match is not None)):
            # Save the resampled view so rotation and scale errors do not
            # get baked into the reference used on subsequent turns.
            if direct is not None:
                self._learn(key, check, np.zeros(2))
            else:
                self._learn(key, patch, np.zeros(2) if frontal else match)
        else:
            self.pending.clear()
        result = _correct(surface, projected, tangent, self.offset, self.deformation)
        if direct is not None and self.previous_pose is not None:
            result = _steady(surface, self.previous_pose, result, quality, dt)
        self.previous_pose = result if direct is not None else None
        return result
