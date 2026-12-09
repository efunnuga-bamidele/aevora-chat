# ADR 0003 — AppImage with self-update from GitHub Releases

**Status:** accepted · 2026-12-09 (same approach as DriveSync)

## Decision
Ship one `AevoraChat-<version>-x86_64.AppImage` built on Ubuntu 22.04 (older glibc), plus
`SHA256SUMS`. The app checks the latest release, downloads it next to the running AppImage,
verifies the checksum and swaps it in atomically; the new version is used on next start.
Libraries that the desktop's graphics drivers also load (libstdc++, libgcc_s, libgbm, libdrm,
zlib/zstd, X11/xcb core, EGL/GL/VA-API/Vulkan loaders) and the font stack are removed from the
bundle, so the newer copies of the desktop are used. Bundling them broke Fedora 45, whose Intel
driver needs a newer libstdc++ (v0.1.1). The build fails if any of the key ones remain.
Spellcheck dictionaries are Chromium's own `.bdic` files, downloaded at build time and checked
for the `BDic` magic header; a release build fails if any is missing.
