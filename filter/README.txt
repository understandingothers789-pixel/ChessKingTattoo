CHESSKINGTATTOO 6.1.0 FOR WINDOWS X64

START WITH AN EXISTING NATIVE OBS SOURCE
Keep Windows Smart App Control enabled. Close the previous filter and any
other app using the webcam. Keep your Chess Potter Live Camera source in OBS.
Extract the whole ZIP. Open the folder containing app.py in File Explorer.
To keep custom settings, copy your old preset into the new folder under the
name settings_v6.1.0.json before launching. The included preset uses Original.

Type cmd in the Explorer address bar and press Enter. Run this command even
if double-clicking Python files opens an editor.

   py -3.12 Start_ChessKingTattoo_v6.1.0.py

The launcher can reuse your existing installation or set up dependencies
with Python 3.12 x64. If you already use the older Downloads environment,
you can also run this command from the same folder.

   "%USERPROFILE%\Downloads\Chess_Potter_Live_Filter_4_6_Standalone\.venv\Scripts\python.exe" app.py --obs-bridge

Add --no-preview to hide the preview while keeping the controls and OBS feed.
Add --sync to compare only frames processed directly by the face tracker.
All four transparent PNGs are in art. Choose a design in Filter Controls.
You can skip the physical tattoo kit for the live filter.

SKIN TRACKING
Choose Original in King design for the classic red king. Adjust placement
before calibration. Turn on Curved forehead tracking, Track skin texture and
Skin ink blend. Click Calibrate forehead. Hold still facing forward until
the status reads Front locked. Turn left, return to center, turn right and
return to center again. Pause briefly at each angle. Look down to your usual
reading angle and back up. Leave calibration alone during these movements.

Front locked means the filter recognizes the original patch directly.
Skin locked means it has a local match, such as a learned side view.
Pose only means it is relying on the face model until skin detail returns.
If the front view won't lock, try soft light on your forehead and hold still
for a few seconds. Moving the tattoo center resets the skin views.

Save settings stores the design and placement. Save skin profile separately
stores small grayscale patches from around the tattoo on this computer. Use
Load skin profile after restoring the same placement. Delete the saved profile
at %USERPROFILE%\.ChessKingTattoo\forehead.npz to remove it from disk.
If you prefer to keep the patches in memory only, skip Save skin profile.

MITTENS IS WATCHING IN 6.1.0
Start the filter normally. The game needs the companion update for 6.1.0.
Click Copy Mittens key and paste it once into the trusted local game's
camera settings. Keep this key private. Any client with it can request
the processed video while the filter runs. Revoke Mittens key invalidates
the previous key. The key lives in %USERPROFILE%\.ChessKingTattoo\mittens.key.
Your browser may ask for local network access or require pairing again
if you move the game or clear its storage.

The service listens on 127.0.0.1 port 18766. Close any conflicting app
and restart the filter if sharing is unavailable. Native OBS continues
independently. A game request creates a small JPEG on a separate thread.
The filter opens the webcam once. No microphone or audio is shared.

During a face detection gap, verified upper-face motion can cover 180 ms.
Recovering with skin means at least four patch matches agree against a
fixed pre-gap reference. Continued matches and motion allow recovery for
up to 800 ms total, including a final fade. When motion also fails, the
entire previous frame can be held for up to 45 ms. The tattoo may still
clear on a long downward glance if the camera loses the face.

RECORDING CHECK
Record 20 seconds in OBS with your normal lighting, glasses and framing.
Hold still for 4 seconds. Turn left and face forward. Turn right and hold
for two seconds. Face forward again, then glance down and back up.
Finish by leaving the frame. Check that the cross stays whole while the
skin is visible. Compare its position and the base against nearby skin
features each time you return to the same angle.
Review at 100% size. Aim for less than 2 pixels of drift at 1080p in 95%
of those comparisons. Watch for shimmer, sudden jumps, disappearing ink
and any ink left behind when you leave. Check output FPS and lip sync.
These are targets for your webcam. Try --sync to compare timing.

FIRST-TIME OBS SETUP
If your native source is already working, skip this section. The Windows ZIP
includes source for the native plugin. A compiled DLL is not included.
For a browser source without a build, run the following command and set
the OBS Browser Source URL to http://127.0.0.1:8765/ at the camera resolution.

   py -3.12 Start_ChessKingTattoo_v6.1.0.py --browser-feed --no-preview

Browser mode uses localhost JPEG. Native mode uses shared memory and sends
video only. Use your existing microphone in OBS.

BUILD THE NATIVE RECEIVER FOR OBS 33.X
The official OBS plugin template is fetched by the build script:
https://github.com/obsproject/obs-plugintemplate
Prerequisites: Windows x64, Git for Windows, CMake 3.28+ (3.30+ recommended),
Visual Studio 2022 or Build Tools with Desktop development with C++ workload
and Windows SDK 10.0.22621, Python 3.12 (or existing V4.6 virtual environment),
and internet to fetch the OBS SDK dependencies. The script prints the template commit and SDK version.
Verify the resulting plugin with your OBS installation.

1. Extract the complete 6.1.0 ZIP to Downloads (or a permanent folder).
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
   plugin. Use the browser option if Windows blocks the plugin.
5. Add Chess Potter Live Camera (Native) to a scene. Reuse that source
   across scenes. No scene collection import is needed.

TEST THE PLUGIN WITHOUT A WEBCAM
Stop the filter first. From this folder, run the test with the same Python
environment that runs the filter. For the local installation, use

   .venv\Scripts\python.exe native_obs\test_camera.py

For the older Downloads environment, use

   "%USERPROFILE%\Downloads\Chess_Potter_Live_Filter_4_6_Standalone\.venv\Scripts\python.exe" native_obs\test_camera.py

Check red, green, blue and white corners and a moving yellow circle in OBS.
Press Ctrl+C and verify the source clears. Restart to check reconnection.
Stop the test before running the live filter.

LICENSE AND TEST COVERAGE
The native plugin source is GPL-2.0-or-later. See native_obs/LICENSE.txt.
The official template, OBS SDK, model and Python libraries have their own
licenses. Windows camera performance and OBS recording need local verification.
