# ADR 0002 — PySide6 + Qt WebEngine, one profile per account, strict navigation

**Status:** accepted · 2026-12-09

## Decision
- PySide6 (same stack as DriveSync) with the separate `PySide6-WebEngine` wheel.
- Each account gets its own named, persistent `QWebEngineProfile` under
  `~/.local/share/aevora-chat/profiles/<id>/`, so accounts never share cookies or storage.
- Only `https://web.whatsapp.com` (plus its `blob:`/`data:` URLs) may load in the main frame;
  every other link opens in the user's browser; `javascript:` and `file:` links are dropped.
- Only notification and microphone (voice notes) permissions are granted, and only to WhatsApp.
- The user agent is a plain Chrome UA for the bundled Chromium major version, because WhatsApp
  Web refuses unknown browsers.
- A web page is always deleted before its profile (Chromium can crash otherwise).
- When user namespaces are blocked, the app asks before running without the Chromium sandbox
  and remembers the answer.
