# ChessKingTattoo

**[Download ChessKingTattoo 6.0.2 for Windows (x64 ZIP)](https://github.com/understandingothers789-pixel/ChessKingTattoo/raw/refs/heads/main/downloads/ChessKingTattoo-6.0.2-Windows.zip?download=1)**

**[Download the 6.0.0 physical tattoo and stencil kit (ZIP)](https://github.com/understandingothers789-pixel/ChessKingTattoo/raw/refs/heads/main/downloads/ChessKingTattoo-6.0.0-Physical.zip?download=1)**

The live filter starts with the **original red king**. Version 6.0.2 follows the visible forehead through deeper downward glances. It damps small tracking errors, softens the ink edges and lets more skin detail show through. Older designs are still available under **King design**.

### Live filter

1. Extract the Windows ZIP and open the folder containing `app.py`. Install Python 3.12 x64 if needed. To reuse custom settings, copy your previous preset into the new folder as `settings_v6.0.2.json` before launch.
2. Close the old filter. In that folder, type `cmd` in the File Explorer address bar and press Enter. Run `py -3.12 Start_ChessKingTattoo_v6.0.2.py`. Accept your existing Chess Potter environment if prompted or allow local setup. Keep Smart App Control enabled.
3. Keep your Chess Potter Live Camera source in OBS. Check **Track skin texture**, **Curved forehead tracking** and **Skin ink blend**. Choose **Original** if you copied an older preset. Set the placement and click **Calibrate forehead**. Hold still facing forward, then slowly look down to your usual reading angle and back up. Pause briefly along the way. Repeat while turning each way.
4. Watch for **Skin locked** and the view count. **Pose only** means the filter is relying on the face model while skin detail is unreliable. **Recovering with skin** means that image motion and forehead texture are helping cover a brief detection gap. The ink clears when tracking evidence runs out.
5. **Save settings** stores placement and design. **Save skin profile** optionally saves small grayscale skin patches in `%USERPROFILE%\.ChessKingTattoo\forehead.npz`. To reuse them, restore the placement and select **Load skin profile**. **Calibrate forehead** starts fresh in memory.

The ZIP includes the Python filter, model, artwork and native OBS plugin source. See [setup instructions](filter/README.txt) for a first-time plugin build or browser feed. [34 automated tests passed on Linux](filter/PACKAGING_TESTS.txt). Live Windows webcam and OBS testing is pending.

### Physical king

Compare 28, 34 and 40 mm heights on the [Letter sizing sheet](physical/King-Size-Guide-Letter.pdf) or the [A4 sizing sheet](physical/King-Size-Guide-A4.pdf). Print at 100% and check the 50 mm line. Use a facial cosmetic transfer supplier or cosmetic stencil film and forehead-safe face paint. The [kit instructions](physical/Read-me.txt) explain which files to use.
