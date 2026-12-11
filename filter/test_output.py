"""Check OBS publication and camera-frame selection without a Windows device."""
from contextlib import ExitStack
import mmap
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch

import cv2
import numpy as np

import app
import settings
from geometry import load_prop
from obs_bridge import HEADER, MAGIC, VERSION, Publisher, frame_header
import test_forehead


class OutputTest(unittest.TestCase):
    def test_design_migration_and_preset_round_trip(self):
        with tempfile.TemporaryDirectory() as folder:
            old = Path(folder) / 'settings_v46.json'
            old.write_text('{"prop":"Chess_Potter_Red_King_Scar.png","offset_x":0.25}')
            cfg, _ = settings.load(folder)
            self.assertEqual(cfg['prop'], 'art/King-Original.png')
            self.assertEqual(cfg['offset_x'], .25)
            for design in ('Original', 'Engraved', 'Weathered', 'Stencil'):
                cfg['prop'] = f'art/King-{design}.png'
                settings.save(folder, cfg)
                self.assertEqual(settings.load(folder), (cfg, settings.PRESET))
                self.assertTrue((app.BASE / cfg['prop']).is_file())

    def test_bgra_shared_memory_layout_and_contention(self):
        sender = Publisher.__new__(Publisher)
        sender.k = MagicMock()
        sender.mutex = object()
        sender.k.WaitForSingleObject.return_value = 0
        image = np.arange(36, dtype=np.uint8).reshape(3, 4, 3)
        with mmap.mmap(-1, HEADER.size + 4*3*4) as memory:
            sender.map = memory
            self.assertTrue(sender.publish(image))
            first = memory[:]
            magic, version, seq, w, h, stride, reserved = HEADER.unpack_from(first)
            self.assertEqual((magic, version, w, h, stride, reserved), (MAGIC, VERSION, 4, 3, 16, 0))
            self.assertGreater(seq, 0)
            self.assertEqual(first[HEADER.size:], cv2.cvtColor(image, cv2.COLOR_BGR2BGRA).tobytes())
            sender.k.WaitForSingleObject.return_value = 258
            self.assertFalse(sender.publish(image[::-1]))
            self.assertEqual(memory[:], first)
            sender.k.ReleaseMutex.assert_called_once()
        with self.assertRaises(ValueError):
            frame_header(1, 3841, 2160)

    def test_custom_png_depth_and_unicode(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / '♚.png'
            pixels = np.full((8, 8, 4), [65535, 0, 65535, 32768], np.uint16)
            path.write_bytes(cv2.imencode('.png', pixels)[1].tobytes())
            prop = load_prop(path)
            self.assertEqual(prop.dtype, np.float32)
            np.testing.assert_allclose(prop[0, 0], [.5, 0., .5, .5], atol=.0001)

    def replay(self, snapshots, frames, last_detection):
        test_forehead.ForeheadTest.setUpClass()
        face = test_forehead.ForeheadTest.face
        final = snapshots[-1][1]
        snapshots = iter(snapshots)
        clock = MagicMock()
        clock.monotonic.return_value = 0.
        root = MagicMock()
        def snapshot():
            seq, tracked = next(snapshots)
            clock.monotonic.return_value = seq/60 + .005
            if tracked == final:
                root.update.side_effect = root.protocol.call_args.args[1]
            points = face if tracked <= last_detection else None
            gray = cv2.cvtColor(frames[tracked], cv2.COLOR_BGR2GRAY)
            result = (tracked, tracked/60, points, (0., 0.), gray, 5., frames[tracked])
            return (seq, seq/60, frames[seq]), result, None, tracked
        with ExitStack() as stack:
            stack.enter_context(patch.object(app.sys, 'argv', ['app.py', '--browser-feed', '--no-preview']))
            stack.enter_context(patch.object(app, 'time', clock))
            stack.enter_context(patch.object(app, 'ttk'))
            tk = stack.enter_context(patch.object(app, 'tk'))
            tk.Tk.return_value = root
            for var in (tk.BooleanVar, tk.DoubleVar, tk.StringVar):
                var.side_effect = lambda value: MagicMock(get=lambda: value)
            stack.enter_context(patch.object(app, 'load', return_value=(app.DEFAULT, None)))
            stack.enter_context(patch.object(app, 'motion_bridge', return_value=None))
            pipe = stack.enter_context(patch.object(app, 'Pipeline')).return_value
            pipe.snapshot.side_effect = snapshot
            feed = stack.enter_context(patch.object(app, 'LocalCameraFeed')).return_value
            app.run()
        return [call.args[0] for call in feed.publish.call_args_list]

    def test_held_camera_frame_can_be_rescued_by_its_own_result(self):
        # After seven matched frames, flow to frame 8 fails. The next
        # snapshot has the exact landmarks for 8 and must publish it once.
        frames = [np.full((480, 640, 3), i+160, np.uint8) for i in range(9)]
        snapshots = [(i, i) for i in range(1, 8)] + [(8, 7), (8, 8)]
        published = self.replay(snapshots, frames, 8)
        self.assertEqual([f[0, 0, 0] for f in published], list(range(161, 169)))
        self.assertTrue(np.any(published[-1] != 168))
        self.assertTrue(np.all(frames[8] == 168))

    def test_verified_detector_gap_keeps_ink_on_moving_texture_then_clears(self):
        rng = np.random.default_rng(131)
        image = rng.integers(75, 200, (480, 640, 3), np.uint8)
        frames = [np.roll(image, max(0, i-20), axis=1) for i in range(76)]
        published = self.replay([(i, i) for i in range(1, 76)], frames, 20)
        self.assertEqual(len(published), 75)
        amounts = [cv2.absdiff(f, orig).sum() for f, orig in zip(published, frames[1:])]
        self.assertGreater(amounts[19], 1000)
        self.assertGreater(min(amounts[20:60]), .9 * amounts[19])
        self.assertLess(np.abs(np.diff(np.float64(amounts[20:]))).max(), .30 * amounts[19])
        self.assertEqual(max(amounts[-5:]), 0)
