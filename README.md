# ChessKingTattoo

**[Download ChessKingTattoo 5.0.3 for Windows (x64 ZIP)](https://github.com/understandingothers789-pixel/ChessKingTattoo/raw/refs/heads/main/downloads/ChessKingTattoo-5.0.3-Windows.zip?download=1)**

The filter retries missed webcam frames and tries lower capture settings, device defaults and Windows Media Foundation when needed.

The red chess king follows the curve of your forehead as you move. Its far edge disappears gradually as you turn, and brief tracking interruptions preserve the last complete frame.

### Getting started

1. Extract the ZIP into a new folder. Install Python 3.12 x64 if needed.
2. The extracted folder is `ChessKingTattoo-5.0.3`. To reuse a custom preset, copy it into the new folder as `settings_v5.0.3.json` before launching. Keep a backup of your original.
3. Close your previous filter and run `Start_Filter.cmd`. The first launch may install dependencies. Use `Start_ChessKingTattoo_v5.0.3.cmd` for native OBS without the preview once dependencies are installed.
4. Keep your existing Chess Potter Live Camera source in OBS. Face forward and hold still until calibration finishes. Check that **Curved forehead tracking** is enabled.

If Smart App Control blocks the launcher, keep it enabled. From the folder containing `app.py`, use your existing filter Python environment to run `python app.py --obs-bridge`.

The ZIP includes the Python filter, model, artwork and native OBS plugin source. For a first-time plugin build or the browser feed option, see the [setup instructions](filter/README.txt).

Ten automated tests passed on Linux, including simulated camera failures. Live Windows webcam and OBS testing is pending.
