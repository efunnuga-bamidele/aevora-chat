# Project state

**Version:** 0.1.1 · **Status:** in first use (Fedora 45, KDE Wayland, Intel Raptor Lake)

## Done
- Core: config (atomic, private), lock (scrypt, backoff, idle), web rules (origin allow-list,
  unread parsing, Chrome user agent), updater, desktop entry + autostart, sandbox detection.
- GUI: main window, sidebar, lock screen, settings dialog, tray, dock badge.
- Tests: core + updater + offscreen GUI with the real web engine (24 tests).
- Packaging: PyInstaller + appimagetool AppImage with Qt WebEngine and .bdic dictionaries.

## Next
- Tested on the owner's laptop with real WhatsApp accounts.
- Possible later: per-account notification sound, "do not disturb" hours, Flatpak.

## Known limits
- Qt WebEngine has no proprietary codecs (H.264/AAC): some videos play only in the system player.
- Voice and video calls are not offered by WhatsApp Web on Linux.
