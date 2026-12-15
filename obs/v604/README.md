# Chess V604 OBS scene collections

Both variants use the V604 Gotham Depth 50 layout and its saved Lua settings.
Live King was reconstructed from V604 Normal using the camera swap in the
original V600 pair. All 18 references still use the same camera UUID.
Normal asks for a local camera device after import. Live King uses the
Chess Potter Native Camera OBS plugin.

1. Extract the ZIP and keep the Lua folder with the two JSON templates.
2. Open Command Prompt in the extracted folder and run
   `py -3.12 prepare_import.py`. It creates two JSON files under Import
   with absolute Lua paths and the saved script settings.
3. In OBS, select **Scene Collection → Import** and choose the desired
   JSON under Import. Use **Tools → Scripts** to confirm all three scripts
   loaded. Keep the extracted folder in place.
4. For Normal, choose your webcam in the standard facecam source.
   For Live King, start ChessKingTattoo and check the native facecam.
   If OBS blocks the plugin, the filter's browser output is available
   at http://127.0.0.1:8765/ in browser-feed mode.
5. Relink the optional image `Play the Board, Not the Clock.png` if you
   use it. The image was referenced in the export and is not bundled.

The original Lua files are included. Their board, Puzzle Rush and quote
source names and required crop filters match both collections. The public
templates omit the original user's absolute paths and webcam device IDs.
Import and live camera behavior still need a check in Windows OBS.
