"""Adaptive landmark filtering and frame alignment using optical flow."""
import math
import cv2
import numpy as np
from pose3d import fade, span, STABLE, UPPER

FLOW_ANCHORS = np.unique(np.r_[STABLE, UPPER])

class Adaptive:
    """Smooth inference noise in coordinates aligned with measured motion."""

    MAX_GAP = .18
    MAX_VERIFIED_GAP = .80

    def __init__(self):
        self.reset()

    def reset(self):
        self.old = self.gray = self.t = self.last_detection = None
        self.skin_confirmed = None
        self._prediction = None

    def predict(self, gray, width, height):
        """Use the same flow for live output and the subsequent AI update."""
        if self.old is None:
            return None
        cached = self._prediction
        if cached is not None and cached[0] is gray and cached[1:3] == (width, height):
            return cached[3]
        result = motion_bridge(self.gray, gray, self.old, width, height)
        self._prediction = gray, width, height, result
        return result

    def recovery_deadline(self):
        if self.last_detection is None:
            return -math.inf
        deadline = self.last_detection + self.MAX_GAP
        if self.skin_confirmed is not None:
            deadline = max(deadline, self.skin_confirmed + .12)
        return min(deadline, self.last_detection + self.MAX_VERIFIED_GAP)

    def recovery_visibility(self, timestamp):
        """Keep short losses opaque, then fade while motion is still verified."""
        if self.last_detection is None:
            return 0.
        end = self.recovery_deadline()
        return fade(timestamp, end - .10, end)

    def update(self, points, t, strength, gray, width, height):
        # Only a genuine detection restarts the hard time limit. Every recovered
        # frame still needs forward/backward motion across the upper face.
        if points is None and t > self.recovery_deadline():
            self.reset()
            return None
        predicted = None
        if (self.old is not None and 0 < t - self.t <= .1 and
                (points is None or strength > 0)):
            predicted = self.predict(gray, width, height)
        # Predictions are valid for one starting pose and image pair only.
        self._prediction = None
        if points is None:
            if predicted is None:
                return None
            filtered = predicted
        else:
            self.last_detection = t
            self.skin_confirmed = None
            filtered = points
            if predicted is not None and predicted.shape == points.shape:
                delta = points - predicted
                error = np.linalg.norm(delta[FLOW_ANCHORS, :2], axis=1)
                unit = max(span(points), 1.)
                relative = np.percentile(error, 75) / unit
                # Blend small discrepancies over several frames. Large changes
                # follow fresh landmarks immediately, including reacquisition.
                confidence = np.clip((.085 - relative) / .05, 0., 1.)
                # Only increase damping when the measured motion and fresh
                # landmarks agree closely. Image motion is applied immediately.
                travel = predicted[FLOW_ANCHORS, :2] - self.old[FLOW_ANCHORS, :2]
                quiet = fade(np.median(np.linalg.norm(travel, axis=1)) / unit, .001, .009)
                tau = (.22 + .22 * quiet * fade(relative, .012, .034)) * math.sqrt(strength)
                weight = confidence * math.exp(-(t - self.t) / tau)
                filtered = points - weight * delta
            elif (self.old is not None and self.old.shape == points.shape and
                  strength > 0 and 0 < t - self.t <= .1):
                # Low-texture frames can lack reliable flow. Dampen small
                # detector fluctuations, releasing quickly on a real move.
                delta = points - self.old
                error = np.median(np.linalg.norm(delta[FLOW_ANCHORS, :2], axis=1))
                unit = max(span(points), 60.)
                weight = math.exp(-(t - self.t) / (.13 * math.sqrt(strength)))
                weight *= fade(error / unit, .009, .027)
                filtered = points - weight * delta
        self.old, self.t, self.gray = filtered, t, gray
        return filtered


def _head_motion(anchors, target, ratio, upper, points, min_area):
    """Fit a small 3D rotation, scale and translation to measured image motion.

    Depth leverage distinguishes a turn from a pan. Robust weights suppress
    sliding contour landmarks. The final check uses an exact rigid rotation.
    """
    center = anchors.mean(axis=0)
    x, y, z = (anchors - center).T
    if np.std(z) < .06 * np.std(x):
        return None
    zeros = np.zeros_like(x)
    ones = np.ones_like(x)
    horizontal = np.column_stack((zeros, z, -y, x, ones, zeros))
    vertical = np.column_stack((-z, zeros, x, y, zeros, ones))
    design = np.vstack((horizontal, vertical))
    motion = (target / ratio - anchors[:, :2]).T.ravel()
    weights = np.ones(len(motion))
    for _ in range(3):
        params, _, rank, _ = np.linalg.lstsq(design * weights[:, None],
                                            motion * weights, rcond=None)
        if rank < 6:
            return None
        error = (design @ params - motion).reshape(2, -1).T * ratio
        residual = np.linalg.norm(error, axis=1)
        weights = np.tile(1 / np.maximum(1., residual), 2)
    if np.linalg.norm(params[:3]) > math.radians(13):
        return None
    rotation = cv2.Rodrigues(params[:3])[0].T
    rotated = ((anchors - center) @ rotation)[:, :2]
    # Refit scale after removing the small-angle approximation.
    w = weights[:len(x)] ** 2
    w /= w.sum()
    measured = target / ratio
    centered = rotated - w @ rotated
    scale = np.sum(w[:, None] * centered * (measured - w @ measured)) / np.sum(w[:, None] * centered**2)
    if not .88 < scale < 1.12:
        return None
    translation = w @ (measured - scale * rotated)
    residual = np.linalg.norm((scale * rotated + translation) * ratio - target, axis=1)
    valid = residual < 2.
    if (valid.mean() < .75 or np.median(residual) > 1.3 or
            not _supported(anchors[:, :2] * ratio, valid, upper, min_area) or np.median(residual[upper]) > 1.5):
        return None
    out = scale * (points - center) @ rotation
    out += [*translation, center[2]]
    return out


def _supported(src, valid, upper, min_area):
    if (valid & upper).sum() < 4 or (valid & ~upper).sum() < 4:
        return False
    hull = cv2.convexHull(np.float32(src[valid]))
    return cv2.contourArea(hull) >= min_area


def motion_bridge(old_gray, new_gray, points, w, h, anchors=None):
    """Transfer a measured 3D pose, falling back to bounded affine flow."""
    if old_gray.shape != new_gray.shape:
        return None
    gh, gw = old_gray.shape
    ratio = np.array([gw / w, gh / h], np.float32)
    source = points if anchors is None else anchors
    p = (source[FLOW_ANCHORS, :2] * ratio).astype(np.float32)
    lk = dict(winSize=(19, 19), maxLevel=3,
              criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 20, .03))
    try:
        q, status, _ = cv2.calcOpticalFlowPyrLK(old_gray, new_gray, p, None, **lk)
        if q is None:
            return None
        back, reverse_status, _ = cv2.calcOpticalFlowPyrLK(new_gray, old_gray, q, None, **lk)
    except cv2.error:
        return None
    if back is None:
        return None
    q = q.reshape(-1, 2)
    keep = ((status.ravel() > 0) & (reverse_status.ravel() > 0)
            & (np.linalg.norm(back.reshape(-1, 2) - p, axis=1) < 1.5))
    if keep.sum() < 10:
        return None
    src, dst = p[keep], q[keep]
    upper = np.isin(FLOW_ANCHORS[keep], UPPER)
    anchors3d = source[FLOW_ANCHORS[keep]]
    min_area = .12 * float(span(source)**2 * ratio.prod())
    if min_area <= 0 or cv2.contourArea(cv2.convexHull(src)) < min_area:
        return None
    # With near-uniform flow, fitting a 3D rotation to subpixel sensor noise
    # can make the tattoo wobble. Use the common displacement in this case.
    shift = np.median(dst - src, axis=0)
    aligned = np.linalg.norm(dst - src - shift, axis=1) < .25
    if aligned.mean() >= .85 and _supported(src, aligned, upper, min_area):
        out = points.copy()
        if np.linalg.norm(shift) >= .012:
            out[:, :2] += shift / ratio
        return out
    rigid = _head_motion(anchors3d, dst, ratio, upper, points, min_area)
    if rigid is not None:
        return rigid
    matrix, inliers = cv2.estimateAffine2D(
        src, dst, method=cv2.RANSAC, ransacReprojThreshold=2., maxIters=150)
    if matrix is None or inliers is None or not np.isfinite(matrix).all():
        return None
    valid = inliers.ravel().astype(bool)
    # Require agreement on the forehead and across the face. A fit supported
    # by a line of points (or by only one side of the head) can fling the decal.
    if valid.mean() < .75 or not _supported(src, valid, upper, min_area):
        return None
    linear = matrix[:, :2]
    determinant = np.linalg.det(linear)
    u, stretch, vt = np.linalg.svd(linear)
    rotation = u @ vt
    roll = abs(math.degrees(math.atan2(rotation[1, 0], rotation[0, 0])))
    if determinant <= 0 or stretch.min() < .82 or stretch.max() > 1.18 or roll > 12:
        return None
    residual = np.linalg.norm(src @ linear.T + matrix[:, 2] - dst, axis=1)
    if np.median(residual) > 1.3 or np.median(residual[upper]) > 1.5:
        return None
    out = points.copy()
    out[:, :2] = ((points[:, :2] * ratio) @ linear.T + matrix[:, 2]) / ratio
    # MediaPipe depth uses horizontal image units.
    out[:, 2] *= math.sqrt(determinant)
    return out
