# Handoff for the Mittens Is Watching Codex chat

Update understandingothers789-pixel/ChessStream-PGN-Recorder on branch
`game/dead-air`. Inspect the latest `dead-air/` sources and build scripts.
I previously used commit `88d30d9`. Implement this in the game and rebuild
the standalone Mittens.html, including its download. I want to double-click
the HTML after starting ChessKingTattoo and OBS and see the processed
camera in the TV on puzzle restart. Remove the dependency on Mittens.py,
Start-Mittens.cmd, OBS Virtual Camera and the old port 18765.

## Use the supplied client

Copy [mittens-client.js](https://github.com/understandingothers789-pixel/ChessKingTattoo/blob/v6.1.0/checks/mittens-client.js)
into the game sources and bundle it locally before cameo.js in every HTML
build. Do not load it from the network at runtime. Check any CSP allows
connect-src http://127.0.0.1:18766. Use the standalone file in a normal
browser profile. Respect browser local network permission decisions.

- Replace the data-native flag and pathname token with TattooCamera.available()
  on startup and retry discovery on restart if needed. Discovery shares no
  frames. It does not imply successful authorization.
- Add a one-time pairing field in Camera settings. Ask me to click Copy
  Mittens key in ChessKingTattoo and paste the 64 hex characters. Trim
  whitespace. Validate by requesting a frame on explicit pairing. A null
  frame means authorized but waiting. Close any test bitmap. Remember the
  key locally in this browser for this file only with my consent. Catch
  storage errors and support session-only use and Forget pairing. Keep it
  out of URLs, logs, exports, synced settings and source code. Treat the
  local HTML as trusted code. Avoid third-party scripts. Moving the HTML,
  clearing storage, private browsing or revocation can require pairing again.
- Automatically prefer a paired filter for opted-in TV cameos unless I
  explicitly selected another device. Preserve the off switch. Do not
  enumerate or open a physical camera for this path or silently fall back
  to getUserMedia. Preserve explicit manual camera use with permission.
- In Cameo.show replace direct() and its fetch('/frame') raw RGBA parser.
  Use the existing session, feed canvas, begin(), fail() and end(). Call
  const read = await TattooCamera.connect(secret) once per cameo, then
  const bitmap = await read(controller.signal) in a single async loop.
  If null, retry after 50 ms within the connection deadline. Otherwise
  resize the canvas only on dimension changes, drawImage(bitmap,0,0),
  then bitmap.close() in finally. Check session identity, failed state and
  abort after every await, including decode. Reveal the canvas and call
  begin() once on the first valid frame. Preserve configured duration,
  static and the transition back to the puzzle. Limit to 30 fps with one
  request in flight. Abort requests, clear timers and clear the canvas on
  every exit, restart, cancellation or pagehide. On missing service,
  bad key, timeout or denied permission, show brief static and continue
  gameplay. Remove old launcher instructions. A retry should work when
  the filter starts after the game.

## Wire protocol for ChessKingTattoo 6.1.0

- GET http://127.0.0.1:18766/v1/status returns exact text ChessKingTattoo/1.
- GET /v1/frame on that same host returns a no-store JPEG up to 640 by 480,
  typically 640 by 360. HTTP 204 means no fresh frame. HTTP 403 means denied.
  The browser supplies Origin null for file pages. HTTP website origins are
  rejected. The client uses no cookies and does not follow redirects.
- X-Mittens contains timestamp:nonce:signature. Timestamp is 13 digit Unix
  milliseconds within 5 seconds. Nonce is 16 fresh random bytes in lowercase
  hex. Signature is lowercase hex HMAC-SHA256 of the UTF-8 string
  `/v1/frame:<timestamp>:<nonce>` using the 32 decoded key bytes.
  The supplied Web Crypto helper handles this and the JPEG decoding.

Test the final file in Windows Brave, including pairing, reload, repeated
restarts, disabled camera, denied access, revocation, port conflict, missing
filter, late startup and cleanup. Confirm the king is visible in the TV
and OBS simultaneously and no second process opens the webcam.
