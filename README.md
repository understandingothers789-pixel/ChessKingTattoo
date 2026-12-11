# ChessKingTattoo

**[Download ChessKingTattoo 6.0.1 for Windows (x64 ZIP)](https://github.com/understandingothers789-pixel/ChessKingTattoo/raw/refs/heads/main/downloads/ChessKingTattoo-6.0.1-Windows.zip?download=1)**

**[Download the 6.0.0 physical tattoo and stencil kit (ZIP)](https://github.com/understandingothers789-pixel/ChessKingTattoo/raw/refs/heads/main/downloads/ChessKingTattoo-6.0.0-Physical.zip?download=1)**

**All four designs are in the Windows ZIP.** In Filter Controls, choose a **King design** and click **Save settings**. The physical kit is optional.

| Original | Engraved | Weathered | Stencil |
| :---: | :---: | :---: | :---: |
| <img src="filter/art/King-Original.png" height="96" alt="Original red king"> | <img src="filter/art/King-Engraved.png" height="96" alt="Engraved red king"> | <img src="filter/art/King-Weathered.png" height="96" alt="Weathered red king"> | <img src="filter/art/King-Stencil.png" height="96" alt="Solid red king"> |

The filter follows a curved forehead surface and checks placement against skin details as you move. Version 6.0.1 requires four consistent frontal samples, keeps the correction through brief texture misses and fades the ink near the end of a prolonged recovery. If tracking becomes unreliable, the filter clears the ink.

### Live filter

1. Extract the Windows ZIP and open the folder containing `app.py`. Install Python 3.12 x64 if needed. To reuse custom settings, copy your previous preset into the new folder as `settings_v6.0.1.json` before launch.
2. Close the old filter. In that folder, type `cmd` in the File Explorer address bar and press Enter. Run `py -3.12 Start_ChessKingTattoo_v6.0.1.py`. Accept your existing Chess Potter environment if prompted or allow local setup. Keep Smart App Control enabled.
3. Keep your Chess Potter Live Camera source in OBS. Check **Track skin texture**, **Curved forehead tracking** and **Skin ink blend**. Set the placement, face forward, then turn slowly each way and nod. Pause briefly at each angle.
4. Watch for **Skin locked** and the view count. **Pose only** means the filter is relying on the face model while skin detail is unreliable. To compare with the previous positioning method, toggle **Track skin texture**.
5. **Save settings** stores placement and design. **Save skin profile** optionally saves small grayscale skin patches in `%USERPROFILE%\.ChessKingTattoo\forehead.npz`. To reuse them, restore the placement and select **Load skin profile**. **Calibrate forehead** starts fresh in memory.

The ZIP includes the Python filter, model, artwork and native OBS plugin source. See [setup instructions](filter/README.txt) for a first-time plugin build or browser feed. 27 automated tests passed on Linux. Live Windows webcam and OBS testing is pending.

### Physical king

Compare 28, 34 and 40 mm heights on the [Letter sizing sheet](physical/King-Size-Guide-Letter.pdf) or the [A4 sizing sheet](physical/King-Size-Guide-A4.pdf). Print at 100% and check the 50 mm line. Use a facial cosmetic transfer supplier or cosmetic stencil film and forehead-safe face paint. The [kit instructions](physical/Read-me.txt) explain which files to use.
