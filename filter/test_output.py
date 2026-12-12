"""Check OBS publication and camera-frame selection without a Windows device."""
from contextlib import ExitStack
import http.client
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

    def test_browser_feed_reuses_connection_and_serves_fresh_frame(self):
        feed = app.LocalCameraFeed(0)
        self.addCleanup(feed.close)
        client = http.client.HTTPConnection('127.0.0.1', feed.port, timeout=3)
        self.addCleanup(client.close)
        self.assertTrue(feed.server.RequestHandlerClass.disable_nagle_algorithm)
        after = '0'
        for value in (25, 160):
            feed.publish(np.full((48, 64, 3), value, np.uint8))
            client.request('GET', '/frame?after=' + after)
            reply = client.getresponse()
            self.assertEqual(reply.status, 200)
            seq = reply.getheader('X-Frame-Id')
            self.assertNotEqual(seq, after)
            image = cv2.imdecode(np.frombuffer(reply.read(), np.uint8), cv2.IMREAD_COLOR)
            self.assertEqual(image.shape, (48, 64, 3))
            self.assertAlmostEqual(image.mean(), value, delta=1)
            after = seq

    def test_native_output_rate_excludes_skipped_publications(self):
        frames = [np.zeros((120, 160, 3), np.uint8)] * 61
        self.replay([(i, i) for i in range(1, 61)], frames, 0, native=True)
        self.assertIn('47.8 output FPS', self.status)
        self.assertIn('12 OBS writes skipped', self.status)

    def replay(self, snapshots, frames, last_detection, native=False, invalid=()):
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
            if tracked in invalid:
                points = np.zeros_like(face)
            gray = cv2.cvtColor(frames[tracked], cv2.COLOR_BGR2GRAY)
            result = (tracked, tracked/60, points, (0., 0.), gray, 5., frames[tracked])
            return (seq, seq/60, frames[seq]), result, None, tracked
        with ExitStack() as stack:
            mode = '--obs-bridge' if native else '--browser-feed'
            stack.enter_context(patch.object(app.sys, 'argv', ['app.py', mode, '--no-preview']))
            if native:
                stack.enter_context(patch.object(app.sys, 'platform', 'win32'))
                stack.enter_context(patch.object(app, 'enable_dpi_awareness'))
                game = stack.enter_context(patch.object(app,'GameFeed')).return_value
                publisher = stack.enter_context(patch('obs_bridge.Publisher')).return_value
                publisher.publish.side_effect = [True, True, True, True, False] * 12
            stack.enter_context(patch.object(app, 'time', clock))
            stack.enter_context(patch.object(app, 'ttk'))
            tk = stack.enter_context(patch.object(app, 'tk'))
            tk.Tk.return_value = root
            for var in (tk.BooleanVar, tk.DoubleVar, tk.StringVar):
                var.side_effect = lambda value: MagicMock(get=lambda: value)
            def string_var(value):
                var = MagicMock(get=lambda: value)
                if value == 'Starting camera...':
                    var.set.side_effect = lambda text: setattr(self, 'status', text)
                return var
            tk.StringVar.side_effect = string_var
            stack.enter_context(patch.object(app, 'load', return_value=(app.DEFAULT, None)))
            pipe = stack.enter_context(patch.object(app, 'Pipeline')).return_value
            pipe.snapshot.side_effect = snapshot
            pipe.tracking_images.side_effect = lambda packet: (
                packet[2], cv2.cvtColor(packet[2], cv2.COLOR_BGR2GRAY))
            feed = stack.enter_context(patch.object(app, 'LocalCameraFeed')).return_value
            app.run()
            if native:
                self.assertEqual(game.publish.call_count, publisher.publish.call_count)
                for left, right in zip(game.publish.call_args_list, publisher.publish.call_args_list):
                    self.assertIs(left.args[0], right.args[0])
                game.close.assert_called_once()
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

    def test_unusable_pose_does_not_poison_motion_recovery(self):
        image = np.random.default_rng(97).integers(75, 200, (480, 640, 3), np.uint8)
        frames = [np.roll(image, max(0, i-20), axis=1) for i in range(31)]
        published = self.replay([(i, i) for i in range(1, 31)], frames, 30,
                                invalid=range(21, 27))
        self.assertEqual(len(published), 30)
        amounts = [cv2.absdiff(f, orig).sum() for f, orig in zip(published, frames[1:])]
        self.assertGreater(min(amounts[20:]), .90 * amounts[19])
