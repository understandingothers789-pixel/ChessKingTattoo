"""Run with python checks/turn.py [path to extracted filter folder]."""
import sys
from dataclasses import replace
from pathlib import Path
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
    patch = replace(model.surface, texture=np.eye(2))
    x = np.arange(320, dtype=np.float32)[None, :]
    y = np.arange(320, dtype=np.float32)[:, None]

    for direction, contrast, bias in [(1, 15, 5), (1, 8, 8), (-1, 15, 3)]:
        rng = np.random.default_rng(88)
        tracker = SkinTracker()
        noise = rng.normal(140, contrast, (200, 200)).astype(np.float32)
        skin = cv2.GaussianBlur(noise, (5, 5), .95)
        rows = []
        for i in range(160):
            yaw = direction * max(0, 45 - abs(i-80)*.82)
            face = model.rotate(yaw) + [12*np.sin(i/19)-74, -12*np.sin(i/7)-19, 0]
            truth = model.project(face)[0]
            u, v, _ = patch.inverse_map(truth, x, y, skin.shape)
            pixels = cv2.remap(skin, u, v, cv2.INTER_LINEAR, borderValue=140)
            pixels += rng.normal(0, 1.8, pixels.shape)
            frame = cv2.cvtColor(pixels.astype(np.uint8), cv2.COLOR_GRAY2BGR)

            # Give only the estimated pose a turn-dependent bias and jitter.
            rotation = np.eye(3)
            scale = 1.
            if i > 12:
                rotation = cv2.Rodrigues(np.radians(rng.normal(0, .28, 3)))[0]
                scale += rng.normal(0, .003)
            pivot = np.r_[truth.center, 0.]
            dx = bias*np.sin(np.radians(yaw*1.5))
            estimate = (face-pivot) @ rotation * scale + pivot + [dx, dx*.25, 0]
            fit = rigid_fit(model.face, estimate)
            pose = projection(model.surface, model.face, estimate, fit)[0]
            start = perf_counter()
            aligned = tracker.refine(frame, model.surface, pose, fit[0], i/60)
            elapsed = (perf_counter() - start) * 1000
            error = np.linalg.norm((aligned.samples-truth.samples)[[4, 40, 76]], axis=1)
            rows.append([abs(yaw), elapsed, tracker.status == 'Skin locked', *error])

        data = np.array(rows)
        print(VERSION, 'direction/contrast/bias', direction, contrast, bias,
              'tracker ms p50/p95', np.percentile(data[:, 1], [50, 95]).round(3))
        for low, high in ((0, 15), (15, 30), (30, 46)):
            group = data[(data[:, 0] >= low) & (data[:, 0] < high)]
            print(f'{low:2d}°+  locks {int(group[:, 2].sum())}/{len(group)}',
                  'p95 px top/center/base', np.percentile(group[:, 3:], 95, axis=0).round(3))


if __name__ == '__main__':
    run(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / 'filter')
