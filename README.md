# ChessKingTattoo

**[Download ChessKingTattoo 5.0.5 for Windows (x64 ZIP)](https://github.com/understandingothers789-pixel/ChessKingTattoo/raw/refs/heads/main/downloads/ChessKingTattoo-5.0.5-Windows.zip?download=1)**

Version 5.0.5 steadies the king during small movements and keeps following the visible forehead through brief gaps in face detection. It measures tracking quality against the calibrated face width so turning sideways is less likely to hide the king.

The filter retries missed webcam frames and tries lower capture settings, device defaults and Windows Media Foundation when needed.

The red chess king follows the curve of your forehead as you move. Its far edge disappears gradually as you turn, and brief tracking interruptions preserve the last complete frame.

### Getting started

1. Extract the ZIP into a new folder. Install Python 3.12 x64 if needed.
2. The extracted folder is `ChessKingTattoo-5.0.5`. To reuse a custom preset, copy it into the new folder as `settings_v5.0.5.json` before launching. Keep a backup of your original.
3. Close the old filter. Double-click `Start_ChessKingTattoo_v5.0.5.py` with Python. If Windows opens an editor, open Terminal in the extracted folder and run `py -3.12 Start_ChessKingTattoo_v5.0.5.py`.
4. Choose your existing Chess Potter Python environment if prompted, or allow the launcher to set up the local dependencies. Keep Smart App Control enabled.
5. Keep your existing Chess Potter Live Camera source in OBS and face forward to calibrate.

The ZIP includes the Python filter, model, artwork and native OBS plugin source. For a first-time plugin build or the browser feed option, see the [setup instructions](filter/README.txt).

Fourteen automated tests passed on Linux, including simulated camera failures. Live Windows webcam and OBS testing is pending.
