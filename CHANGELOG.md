# Changelog

All notable changes to this project are documented here. Versions follow SemVer.

## [0.1.1] — 2026-12-09

### Fixed
- Crash on start on newer distributions (seen on Fedora with Intel graphics): the AppImage
  bundled an older C++ runtime and other system libraries, so the desktop's graphics driver
  could not load. Those libraries now come from the desktop itself.
- Update check failed with "certificate verify failed" on Fedora: HTTPS now uses certifi's
  certificate list.

## [0.1.0] — 2026-12-09

### Added
- WhatsApp Web in its own window, with up to 9 separate accounts and a sidebar to switch.
- Unread counts per account, on the tray icon and on the dock icon; native notifications
  with an option to hide message previews; mute per account.
- App lock (PIN or password, scrypt-hashed) with idle lock, lock on start, retry backoff and
  blur-until-hover.
- Spellcheck (en-GB, en-US, pt-PT), theme, zoom per account, download folder, videos opened in
  the system player.
- Start on login (minimised), close to tray, single instance.
- Self-updating AppImage via GitHub Releases with SHA-256 verification; CI and release workflows.
