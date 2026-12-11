CHESSKINGTATTOO 6.0.1 FOR WINDOWS X64

START WITH AN EXISTING NATIVE OBS SOURCE
Keep Windows Smart App Control enabled. Close the previous filter and any
other app using the webcam. Keep your Chess Potter Live Camera source in OBS.
Extract the whole ZIP. Open the folder containing app.py in File Explorer.
To keep custom settings, copy your old preset into the new folder under the
name settings_v6.0.1.json before launching. The included preset uses Original.

Type cmd in the Explorer address bar and press Enter. Run this command even
if double-clicking Python files opens an editor.

   py -3.12 Start_ChessKingTattoo_v6.0.1.py

The launcher can reuse your existing installation or set up dependencies
with Python 3.12 x64. If you already use the older Downloads environment,
you can also run this command from the same folder.

   "%USERPROFILE%\Downloads\Chess_Potter_Live_Filter_4_6_Standalone\.venv\Scripts\python.exe" app.py --obs-bridge

Add --no-preview to hide the preview while keeping the controls and OBS feed.
Add --sync to compare only frames processed directly by the face tracker.
All four transparent PNGs are in art. Choose a design in Filter Controls.
You can skip the physical tattoo kit for the live filter.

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

WHAT CHANGED IN 6.0.1
The first skin view needs four consistent frames. A brief texture mismatch
keeps the correction attached to the moving face for 50 ms. Longer texture
loss eases the correction back to the face model. This is separate from
losing the face itself. With verified image motion after face detection
drops, the ink starts fading at 80 ms and clears by 180 ms of camera time.
If motion also fails, a brief hold of the whole frame lasts up to 45 ms.
The filter can use a late result for a held frame. A long stall fades back
in on return. Saving a skin profile uses a confirmation that keeps video
running. Native OBS writes BGRA pixels directly into the shared buffer.

RECORDING CHECK
Use your normal lighting, glasses and framing. Check the actual output FPS
and camera resolution in the controls. Record 20 seconds in OBS at source
resolution with the microphone on. Hold still for 3 seconds, turn slowly
both ways, look down, tilt, glance quickly, then leave and re-enter the shot.
Review frame by frame at 100%. Compare the cross and base to the same two
nearby skin features on repeated passes through the same angle. Aim for
under 2 pixels of displacement at 1080p on at least 95% of those comparisons.
Look for single-frame disappearances while that patch of skin is still
visible, or any ink left on the background. Check lip sync. Try --sync for
comparison. This is a target for a real camera test, not a measured result.

FIRST-TIME OBS SETUP
If your native source is already working, skip this section. The Windows ZIP
includes source for the native plugin. A compiled DLL is not included.
For a browser source without a build, run the following command and set
the OBS Browser Source URL to http://127.0.0.1:8765/ at the camera resolution.

   py -3.12 Start_ChessKingTattoo_v6.0.1.py --browser-feed --no-preview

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

1. Extract the complete 6.0.1 ZIP to Downloads (or a permanent folder).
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
