Double-click Start_ChessKingTattoo_v6.0.0.py with Python 3.12 to start.
Keep Smart App Control enabled.

CHESS POTTER LIVE FILTER 6.0.0 — NATIVE CAMERA DEVELOPMENT BUILD
Windows x64; target OBS Studio 33.x (installed, non-portable by default).

IMPORTANT: This package contains complete Python application and C source code
for the native OBS plugin. No compiled Windows DLL or digital signature is
included. The Windows compile/install and live camera tests must be performed
on Windows before relying on this version for recording. V4.9 / V5.58 remain
fully usable as the fallback. Do not turn off Windows Smart App Control.

SKIN TRACKING
Choose Original, Engraved, Weathered or Stencil in King design. Adjust placement
before calibration. Turn on Curved forehead tracking, Track skin texture and
Skin ink blend. Face forward, then slowly turn both ways and nod. Pause briefly
at each angle. Skin locked means the camera details agree. Pose only means the
filter is using the face model until it can match the skin again. Soft front
lighting and a clear view of the forehead help. Use Calibrate forehead to start
fresh. Moving the tattoo center also starts a new set of skin views.

Save settings stores the design and placement. Save skin profile separately
stores small grayscale patches from around the tattoo on this computer. Use
Load skin profile after restoring the same placement. Delete the saved profile
at %USERPROFILE%\.ChessKingTattoo\forehead.npz to remove it from disk.
If you prefer to keep the patches in memory only, skip Save skin profile.

WHAT CHANGED
- The filter aligns landmarks using measured image motion before smoothing.
  It uses the calibrated face width when assessing a sideways turn.
- During brief gaps in detection, the status can show Recovering. The filter
  follows verified motion for up to 180 ms after the last face detection.
  It clears the ink when tracking evidence runs out.
- Native mode sends the entire rendered BGR camera frame as raw BGRA through a
  named Windows shared memory buffer in the local login session. No HTTP,
  browser decoding, extra JPEG compression, preview cropping or scaling.
- Latest-frame transport; publisher uses a nonblocking mutex and skips frames
  on contention. Receiver copies only a fresh frame, releases the mutex before
  sending to OBS, uses unbuffered async video, clears a stopped/stale image, and
  reconnects when the producer returns. Not zero-copy. No audio in the plugin.
- Curved forehead tracking fits a surface to your calibration and wraps the
  red king around it. The far edge disappears as it turns away. The existing
  mesh preference controls this option. The saved preset and native plugin
  protocol remain compatible.
- If motion is uncertain, the renderer briefly uses camera frames paired with
  their own tracking results. An isolated loss can hold the whole picture
  for up to 45 ms. Sustained loss clears the tattoo.
- For an existing V5 native OBS setup, extract into a separate folder, close
  the old filter and run py -3.12 Start_ChessKingTattoo_v6.0.0.py. Keep your existing OBS source.
  Copy your previous preset into the new folder as settings_v6.0.0.json if
  you want to reuse a customized preset. Face forward and hold still until
  calibration finishes. Enable Curved forehead tracking in the controls.
  To compare matched frames only, use py -3.12 Start_ChessKingTattoo_v6.0.0.py --sync.
- --browser-feed selects the V4.9 localhost JPEG fallback instead of native mode.
- --no-preview turns off the preview entirely; filter controls remain available.

FIRST: BUILD THE NATIVE OBS RECEIVER (ONE TIME)
The official OBS plugin template is fetched by the build script:
https://github.com/obsproject/obs-plugintemplate
Prerequisites: Windows x64, Git for Windows, CMake 3.28+ (3.30+ recommended),
Visual Studio 2022 or Build Tools with Desktop development with C++ workload
and Windows SDK 10.0.22621, Python 3.12 (or existing V4.6 virtual environment),
and internet to fetch the OBS SDK dependencies. The template currently targets
OBS SDK 31.1.1; that is the template's SDK, not a downgrade of your installed
OBS. Actual compatibility with your OBS 33 installation must be verified.

1. Extract the complete 6.0.0 ZIP to Downloads (or a permanent folder).
2. Open CMD in that folder. Run:
   py -3.12 native_obs\build_plugin.py
   The script clones the official template in native_obs/_build_template, copies
   the included C files, configures and builds its windows-x64 preset, and stages
   the DLL in native_obs/dist/chess-potter-native-camera. It logs template commit
   and SDK version. No existing OBS files are changed during the build.
3. Close OBS, then run:
   py -3.12 native_obs\build_plugin.py --install
   If Windows denies writing to ProgramData, open an elevated CMD for this
   installation step only (do not run the filter/OBS elevated). The install
   targets %ProgramData%\obs-studio\plugins\chess-potter-native-camera\ for
   OBS 33+, with the DLL and data folder beside each other. Portable OBS 33:
   py -3.12 native_obs\build_plugin.py --install --plugin-root "C:\path\to\portable-obs\plugins"
4. Open OBS and confirm Sources > + lists Chess Potter Live Camera (Native).
   If absent, inspect Help > Log Files > View Current Log. A custom unsigned
   DLL may be blocked by Windows policy, or OBS may reject an incompatible
   plugin. Keep V5.58 / V4.9 rather than weakening system security.
5. Only after confirming the source exists, import Chess_V559_LiveKing.json.
   Normal V5.59 needs no custom plugin. All layouts/scene names are unchanged.

SECOND: LAUNCH
Close other camera apps and direct camera sources (including OBS Normal). In
CMD in the 6.0.0 folder, run:
   py -3.12 Start_ChessKingTattoo_v6.0.0.py --no-preview
The launcher asks before using a previous V4.6 environment or installing dependencies.
Optional preview: py -3.12 Start_ChessKingTattoo_v6.0.0.py
Manual command from 6.0.0 folder using the existing V4.6 environment:
   "..\Chess_Potter_Live_Filter_4_6_Standalone\.venv\Scripts\python.exe" app.py --width 1920 --height 1080 --fps 60 --tracking-fps 60 --tracking-width 768 --no-preview
No added dependency is needed for the native Python sender. Close the filter
before switching to the Normal collection, so only one app opens the webcam.
Face forward for calibration and save settings explicitly as before.

THIRD: SMOKE TEST BEFORE RECORDING
- For a webcam-free check, close the filter, then run from 6.0.0:
  "..\Chess_Potter_Live_Filter_4_6_Standalone\.venv\Scripts\python.exe" native_obs\test_camera.py
- Add the native source in OBS. Check red/green/blue/white corners and the moving
  yellow circle. Press Ctrl+C in the test and check the source clears promptly;
  restart and verify it reconnects. Then stop test and run the filter.
- Check that the source is 1920x1080 if camera negotiates that resolution;
  check red king placement, motion and actual output FPS in controls.
- Minimize both controls and preview. Record for 30 seconds and verify full
  camera field, no gray strips, smooth motion, and microphone lip sync.
- Actual 60 FPS and CPU/latency savings are not guaranteed; measure on your PC.

ROLLBACK / FALLBACK
Close the app and switch to OBS V5.58 Live King. Launch V4.9 as before, or run:
   py -3.12 Start_ChessKingTattoo_v6.0.0.py --browser-feed --no-preview
That explicitly uses JPEG at quality 92 over localhost. Do not import V5.59
Live King if the native source is unavailable. V5.59 Normal is independent.
To uninstall the new plugin, close OBS and remove only the
%ProgramData%\obs-studio\plugins\chess-potter-native-camera folder.

LICENSE / SOURCES
The new native plugin source is GPL-2.0-or-later to match libobs. See
native_obs/LICENSE.txt. The official template and OBS SDK are fetched from
upstream; their licenses apply. Your red king and personal settings stay local.
Existing model and Python dependencies have their own licenses.
