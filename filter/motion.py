"""Adaptive landmark filtering and frame alignment using optical flow."""
import math
import cv2
import numpy as np
from pose3d import span, STABLE, UPPER

FLOW_ANCHORS = np.unique(np.r_[STABLE, UPPER])

class Adaptive:
    """Speed-adaptive low-pass: slow jitter suppressed, fast motion follows quickly."""
    def __init__(self):self.old=None;self.t=None
    def reset(self):self.old=None;self.t=None
    def update(self,p,t,strength):
        if self.old is None or self.t is None or t-self.t>.15 or strength<=0:
            self.old=p.copy();self.t=t;return p.copy()
        dt = max(.001, t - self.t)
        delta = p[FLOW_ANCHORS, :2] - self.old[FLOW_ANCHORS, :2]
        velocity = np.percentile(np.linalg.norm(delta, axis=1), 75) / max(span(p), 1) / dt
        cutoff=3+10*(1-strength)+min(70,velocity*18); alpha=1-math.exp(-2*math.pi*cutoff*dt)
        self.old=self.old+(p-self.old)*alpha;self.t=t;return self.old.copy()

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
