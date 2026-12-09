# ADR 0003 — AppImage with self-update from GitHub Releases

**Status:** accepted · 2026-12-09 (same approach as DriveSync)

## Decision
Ship one `AevoraChat-<version>-x86_64.AppImage` built on Ubuntu 22.04 (older glibc), plus
`SHA256SUMS`. The app checks the latest release, downloads it next to the running AppImage,
verifies the checksum and swaps it in atomically; the new version is used on next start.
The bundle keeps only Python, its own helper libraries (OpenSSL, libffi, SQLite, bz2, lzma) and
the PySide6/Qt wheel files, plus a few xcb helpers; every other library comes from the desktop,
exactly as when PySide6 is installed with pip. Bundling the build machine's libraries
(libstdc++, Mesa's GBM, glib, NSS, SELinux...) broke Fedora 45 (v0.1.1). The build fails if key
ones remain, and CI starts every AppImage for 25 s inside Fedora and Ubuntu 24.04 containers.
Spellcheck dictionaries are Chromium's own `.bdic` files, downloaded at build time and checked
for the `BDic` magic header; a release build fails if any is missing.
