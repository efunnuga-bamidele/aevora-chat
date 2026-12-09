# ADR 0003 — AppImage with self-update from GitHub Releases

**Status:** accepted · 2026-12-09 (same approach as DriveSync)

## Decision
Ship one `AevoraChat-<version>-x86_64.AppImage` built on Ubuntu 22.04 (older glibc), plus
`SHA256SUMS`. The app checks the latest release, downloads it next to the running AppImage,
verifies the checksum and swaps it in atomically; the new version is used on next start.
Bundled fontconfig/freetype/expat are removed so the desktop's own font stack is used.
Spellcheck dictionaries are Chromium's own `.bdic` files, downloaded at build time and checked
for the `BDic` magic header; a release build fails if any is missing.
