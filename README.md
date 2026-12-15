# ChessKingTattoo

**[Download ChessKingTattoo 6.1.0 + OBS V604 Studio Timing (Windows ZIP)](https://github.com/understandingothers789-pixel/ChessKingTattoo/raw/refs/heads/main/downloads/ChessKingTattoo-6.1.0-OBS-V604-Studio-Timing.zip?download=1)**

**Arrow keys** — Click **Instant** below the board to animate one move at a time. Shift + arrow temporarily switches modes. Set pauses and travel in seconds under **Moves → Move timing**. **To all** copies a row across the active line.

**Studio Timing** opens on **1. Rb6!! a6 2. Rxa6#** with all nine Black replies available. If a draft opens, click **Rook sacrifice**. Lichess uses online standard move and capture samples. Chess.com tries its default MP3 paths. Both fall back to soft taps if unavailable. Choose **Soft wood (offline)** for local playback only.

**Already using Studio Startup Fix?** Close Studio, replace just `Start_Studio.py` and `OBS Chess Board.html` in your existing bundle with the new copies, then restart. No OBS reimport is needed.

**First time** — Extract the bundle, run `py -3.12 Start_Studio.py`, import **Import into OBS - Live King.json** and select **Chess Studio V604 Startup Fix - Live King**. Keep the folder in place. [Setup and troubleshooting](obs/studio/START-HERE.txt)

For a direct webcam without the tattoo, use **Import into OBS - Normal.json** and start with `py -3.12 Start_Studio.py --normal`. The two files are alternatives.

**Open OBS to start Live King** — Under **Tools → Scripts → Chess_Studio.lua**, enable **Start Studio automatically with this collection** once. Leave the collection selected. Click **Open capture view** in the editor to share your board with **03E** and **Vertical 09**. These two scenes use system playback, so other desktop sounds can also be recorded. Close Filter Controls separately when finished.

**Vertical 10** uses the Lichess analysis board with the eval bar visible. **Vertical 11** uses Chess.com Play. Select each Brave window once and adjust its vertical crop in **Chess_Studio.lua** if needed. Windows OBS and Aitum still need a live check.

**[Download ChessKingTattoo 6.1.0 for Windows (x64 ZIP)](https://github.com/understandingothers789-pixel/ChessKingTattoo/raw/refs/heads/main/downloads/ChessKingTattoo-6.1.0-Windows.zip?download=1)**

**[Download OBS V604 Gotham Depth 50 collections and Lua scripts](https://github.com/understandingothers789-pixel/ChessKingTattoo/raw/refs/heads/main/downloads/Chess-OBS-V604-Gotham-Depth-50.zip?download=1)**

Includes Normal and the reconstructed Live King collection. See the [OBS import steps](obs/v604/README.md).

**[Download the 6.0.0 physical tattoo and stencil kit (ZIP)](https://github.com/understandingothers789-pixel/ChessKingTattoo/raw/refs/heads/main/downloads/ChessKingTattoo-6.0.0-Physical.zip?download=1)**

The live filter starts with the **original red king**. Version 6.1.0 adds automatic local sharing for **Mittens Is Watching** while native OBS receives the full processed video. The game needs the [companion update](MITTENS.md). Once that update is installed, click **Copy Mittens key** in Filter Controls and paste it once in the trusted local game’s camera settings. **Revoke Mittens key** disconnects paired clients.

### Live filter

1. Extract the Windows ZIP and open the folder containing `app.py`. Install Python 3.12 x64 if needed. To reuse custom settings, copy your previous preset into the new folder as `settings_v6.1.0.json` before launch.
2. Close the old filter. In that folder, type `cmd` in the File Explorer address bar and press Enter. Run `py -3.12 Start_ChessKingTattoo_v6.1.0.py`. Accept your existing Chess Potter environment if prompted or allow local setup. Keep Smart App Control enabled.
3. Keep your Chess Potter Live Camera source in OBS. Check **Track skin texture**, **Curved forehead tracking** and **Skin ink blend**. Choose **Original** if you copied an older preset. Set the placement and click **Calibrate forehead**. Face forward until the controls show **Front locked**. Turn left, return to center, then repeat to the right. Pause briefly each time. Slowly look down to your reading angle and back up.
4. **Front locked** means the filter recognizes the original patch directly. **Skin locked** means it has a local texture match. **Pose only** means it is using the face model. If the front view won't lock, try soft light on your forehead and recalibrate. The ink clears when tracking evidence runs out.
5. **Save settings** stores placement and design. **Save skin profile** optionally saves small grayscale skin patches in `%USERPROFILE%\.ChessKingTattoo\forehead.npz`. To reuse them, restore the placement and select **Load skin profile**. **Calibrate forehead** starts fresh in memory.

The ZIP includes the Python filter, model, artwork and native OBS plugin source. See [setup instructions](filter/README.txt) for a first-time plugin build or browser feed. [64 automated tests passed on Linux](filter/PACKAGING_TESTS.txt). Live Windows webcam and OBS testing is pending.

### Physical king

Compare 28, 34 and 40 mm heights on the [Letter sizing sheet](physical/King-Size-Guide-Letter.pdf) or the [A4 sizing sheet](physical/King-Size-Guide-A4.pdf). Print at 100% and check the 50 mm line. Use a facial cosmetic transfer supplier or cosmetic stencil film and forehead-safe face paint. The [kit instructions](physical/Read-me.txt) explain which files to use.
