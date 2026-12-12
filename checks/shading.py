"""Measure motion relative to shaded skin. Run python checks/shading.py [filter folder]."""
from dataclasses import replace
from pathlib import Path
import sys
from time import perf_counter

import cv2
import numpy as np


def run(folder):
    sys.path.insert(0, str(folder.resolve()))
    from pose3d import rigid_fit
    from renderer import projection
    from settings import VERSION
    from skin import SkinTracker
    from test_forehead import ForeheadTest

    cv2.setNumThreads(2)
    model = ForeheadTest()
    model.setUpClass()
    # Make the rendered temple rounder and steeper than the fitted model.
    surface = replace(model.surface, texture=np.eye(2),
                      curvature=model.surface.curvature + [.22, .12],
                      slope=model.surface.slope + [-.07, .05])
    y, x = np.indices((320, 320), dtype=np.float32)
    v, u = np.indices((260, 260), dtype=np.float32)
    print(VERSION, 'jitter and position error in px at top, center, base')
    cases = [
        # name, texture contrast, camera noise, yaw, varying light, hold still
        ('still', 1.3, 2, False, False, True),
        ('small movement', 6, 2, False, False, False),
        ('moving shadow', 3, 2.5, False, True, False),
        ('dim', 2, 2.5, False, True, False),
        ('turn', 6, 2, True, False, False),
        ('shaded turn', 3, 2.5, True, True, False),
        ('very little texture', .8, 2.5, True, False, False),
    ]
    for name, contrast, noise, turn, dim, still in cases:
        rng = np.random.default_rng(224)
        tracker = SkinTracker()
        fine = cv2.GaussianBlur(rng.normal(size=u.shape).astype('f'), (9, 9), 1.3)
        broad = cv2.GaussianBlur(rng.normal(size=u.shape).astype('f'), (23, 23), 4.5)
        detail = contrast * (fine/fine.std() + .8*(broad/broad.std()))
        for cx, cy in [(173, 90), (106, 149), (152, 113), (70, 84), (103, 66), (189, 131)]:
            detail -= 7*np.exp(-((u-cx)**2 + (v-cy)**2)/16)
        errors, times = [], []
        locks = 0
        for i in range(160):
            m = 0 if still else max(i-20, 0)
            yaw = 32*np.sin(m*.043) if turn else 0.
            location = [-74 + min(m/10, 1)*np.sin(m/10)*4, -19 + 2*np.sin(m/8), 0]
            face = model.rotate(yaw) + location
            fit = rigid_fit(model.face, face)
            truth = projection(surface, model.face, face, fit)[0]
            tx, ty, _ = surface.inverse_map(truth, x, y, detail.shape)
            tile = cv2.remap(detail, tx, ty, cv2.INTER_LINEAR)
            shade = .68 + .25*np.tanh((truth.center[0]-x + 20*np.cos(m/9))/28)
            if dim and i > 22:
                shade *= .76 + .21*np.cos(m/10)
            pixels = (155+tile)*shade + rng.normal(0, noise, x.shape)
            frame = cv2.cvtColor(np.clip(pixels, 0, 255).astype('uint8'), cv2.COLOR_GRAY2BGR)

            # Perturb only the estimated landmarks. Keep the camera image independent.
            jitter = rng.normal(0, .22, 3) if i >= 8 else np.zeros(3)
            rotation = cv2.Rodrigues(np.radians(jitter))[0]
            drift = np.array([1.8*np.sin(m/13), .8*np.sin(m/17), 0.])
            delta = (rng.normal(0, .35, 3) if i >= 8 else np.zeros(3)) + drift
            estimate = (face-model.pivot) @ rotation + model.pivot + delta
            fit = rigid_fit(model.face, estimate)
            pose = projection(model.surface, model.face, estimate, fit)[0]
            start = perf_counter()
            output = tracker.refine(frame, model.surface, pose, fit[0], i/60)
            times.append((perf_counter()-start)*1e3)
            locks += tracker.status == 'Skin locked'
            if i >= 20:
                errors.append((output.samples-truth.samples)[[4, 40, 76]])

        steps = np.diff(errors, axis=0)
        jitter = np.sqrt(np.mean(np.sum(steps**2, axis=2), axis=0))
        p95 = np.percentile(np.linalg.norm(errors, axis=2), 95, axis=0)
        print(name, 'locks', locks, 'RMS jitter', jitter.round(3), 'p95', p95.round(3),
              'tracker ms p50/p95', np.percentile(times, [50, 95]).round(3))


if __name__ == '__main__':
    run(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / 'filter')
