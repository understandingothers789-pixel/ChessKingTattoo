"""Project and shade the calibrated forehead surface in a small camera ROI."""
import math
import cv2
import numpy as np
from pose3d import fade, span

OVAL=np.array([10,338,297,332,284,251,389,356,454,323,361,288,397,365,379,378,400,377,152,148,176,149,150,136,172,58,132,93,234,127,162,21,54,103,67,109])

def pitch_visibility(pitch, absolute_pitch=None):
    """An upward tilt hides the brow. Looking down exposes the forehead."""
    if not np.isfinite(pitch):return 0.
    a=abs(pitch)
    if absolute_pitch is not None:
        if not np.isfinite(absolute_pitch):return 0.
        a=max(a,abs(absolute_pitch))
    down = 1 - fade(pitch, 8., 22.)
    # Canonical pitch is unsigned and can spike relative to calibration.
    # On a nod the fitted surface determines which pixels face the camera.
    return down + (1 - down) * fade(a, 48., 56.)

def projection(decal, ref, points, fit, absolute=None, perspective=True):
    if decal is None or fit is None or points is None:
        return None, 0., 'Waiting for stable geometry'
    rotation, scale, _, error = fit
    if not np.isfinite(rotation).all() or not np.isfinite(scale):
        return None, 0., 'Invalid pose'
    nx, ny, nz = -rotation[2]
    yaw = math.degrees(math.atan2(nx, -nz))
    pitch = math.degrees(math.atan2(ny, math.hypot(nx, nz)))
    visibility = fade(error, .055, .13)
    visibility *= pitch_visibility(pitch, absolute[1] if absolute is not None else None)
    # At profile the near temple can still face the lens. Use the local
    # surface normal to extend the turn range only for a visible patch.
    # The unsigned global yaw cannot distinguish the two temples.
    normal = np.r_[decal.slope, -1.] @ decal.axes @ rotation
    facing = -normal[2] / np.linalg.norm(normal)
    near = (1 - fade(facing, .10, .45)) * (1 - fade(abs(nx), .35, .75))
    near *= fade(abs(ny), .60, .80)  # retain the limit for a full downward nod
    turn = math.degrees(math.atan2(math.hypot(nx, ny), -nz))
    visibility *= fade(turn, 78. + 14.*near, 90. + 14.*near)
    if not perspective:
        # Constant-size mode still needs to disappear on the far temple.
        visibility *= 1 - fade(facing, .08, .40)
    projected = decal.project(fit, ref, points, perspective)
    if not np.isfinite(projected.samples).all():
        return None, 0., 'Invalid projection'
    return projected, visibility, f'Yaw {yaw:+.0f}° | pitch {pitch:+.0f}°'


class Temporal:
    """Keep opacity across short gaps without reusing old screen coordinates."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.last = None
        self.alpha = 0.

    def hold_frame(self, now):
        # Leave the complete previous camera image on screen for a brief miss.
        # Returning False resumes live video even if the face has disappeared.
        if self.last is not None and self.alpha > .002 and now - self.last <= .045:
            return True
        self.reset()
        return False

    def update(self, target, now, dt):
        if self.last is not None and now - self.last > .15:
            self.reset()
        # Geometry is already filtered in camera time. Only smooth reappearance.
        # A stalled camera or dialog must not turn a long pause into a
        # near-instant jump to full opacity on the first returning frame.
        elapsed = min(dt, 1/60) if self.last is None else dt
        self.last = now
        gain = 1 - math.exp(-min(.1, max(.001, elapsed)) / .034)
        self.alpha = min(target, self.alpha + gain * (target - self.alpha))
        return self.alpha


def filter_texture(prop, target_height):
    """Average fine PNG details before sampling to avoid shimmer in motion."""
    h, w = prop.shape[:2]
    height = max(2, round(1.5 * target_height))
    if height >= h:
        return prop
    return cv2.resize(prop, (max(2, round(w * height / h)), height),
                      interpolation=cv2.INTER_AREA)


def composite(frame, prop, surface, projected, opacity, points, skin_blend=True, motion=None):
    """Clip ink to the visible surface and preserve local skin luminance."""
    if projected is None or opacity <= .002 or points is None:
        return 0.
    h, w = frame.shape[:2]
    samples = projected.samples
    x0, y0 = np.maximum(0, np.floor(samples.min(0)).astype(int) - 2)
    x1, y1 = np.minimum([w, h], np.ceil(samples.max(0)).astype(int) + 3)
    if x1 <= x0 or y1 <= y0:
        return 0.
    x = np.arange(x0, x1, dtype=np.float32)[None, :]
    y = np.arange(y0, y1, dtype=np.float32)[:, None]
    maps = surface.inverse_map(projected, x, y, prop.shape)
    if maps is None:
        return 0.
    map_x, map_y, facing = maps
    overlay = cv2.remap(prop, map_x, map_y, cv2.INTER_LINEAR,
                        borderMode=cv2.BORDER_CONSTANT)
    if skin_blend:
        # Slight pigment diffusion in camera pixels. Filter premultiplied color
        # and alpha together so translucent edges don't acquire a dark fringe.
        # A ray with no front-facing intersection cannot contribute pigment
        # to its neighbors, even if the clamped quadratic yields a valid UV.
        overlay[facing <= 0.] = 0.
        unit = np.linalg.norm(projected.basis) / math.sqrt(2)
        sigma = min(1.1, .46 + .0012 * unit)
        overlay = cv2.GaussianBlur(overlay, (5, 5), sigma, borderType=cv2.BORDER_CONSTANT)
    # Approximate a short exposure along the observed travel. Blur the
    # premultiplied pigment and alpha together before silhouette clipping.
    if skin_blend and motion is not None:
        travel = np.linalg.norm(motion)
        if 2 < travel < .18 * span(points):
            dx, dy = motion * min(.16, 1.8 / travel)
            transform = np.float32([[1, 0, dx], [0, 1, dy]])
            shape = (overlay.shape[1], overlay.shape[0])
            forward = cv2.warpAffine(overlay, transform, shape)
            transform[:, 2] *= -1
            backward = cv2.warpAffine(overlay, transform, shape)
            overlay = .5 * overlay + .25 * (forward + backward)
    ink = overlay[:, :, 3]
    total = float(ink.sum())
    if total < 1e-6:
        return 0.
    boundary = np.vstack((points[OVAL, :2], projected.outline)) - [x0, y0]
    hull = cv2.convexHull(np.rint(boundary).astype(np.int32))
    mask = np.zeros(ink.shape, np.uint8)
    cv2.fillConvexPoly(mask, hull, 255, lineType=cv2.LINE_AA)
    edge = cv2.GaussianBlur(mask, (5, 5), .85)
    visible = facing * (np.minimum(mask, edge).astype(np.float32) / 255.)
    strength = (visible * np.clip(opacity, 0., 1.))[:, :, None]
    roi = frame[y0:y1, x0:x1]
    skin = roi.astype(np.float32)
    # The PNG is premultiplied. Multiplicative ink carries skin texture through
    # the pigment and remains well defined at partially transparent edges.
    pigment = overlay[:, :, :3]
    alpha = ink[:, :, None]
    if skin_blend:
        # Pigment lies below the reflective skin surface. Attenuate the
        # underlying color more than fine pores, camera grain and highlights.
        base = cv2.GaussianBlur(skin, (5, 5), 1.)
        light = cv2.cvtColor(base, cv2.COLOR_BGR2GRAY)
        highlight = np.clip((light - 165.) / 90., 0., 1.)[:, :, None]
        diffuse = .60 * base + .40 * skin
        out = skin + diffuse * (.66 * strength * (pigment - alpha) * (1. - .75 * highlight))
    else:
        out = skin * (1. - strength * alpha) + pigment * (255. * strength)
    roi[:] = np.rint(np.clip(out, 0, 255)).astype(np.uint8)
    return float((ink * visible).sum() / total)
