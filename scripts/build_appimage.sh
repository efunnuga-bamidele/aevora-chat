#!/usr/bin/env bash
# Builds AevoraChat-<version>-x86_64.AppImage with the Qt web engine and spellcheck dictionaries.
# Usage: scripts/build_appimage.sh            (run from the repository root)
# Needs: python3 with the project + pyinstaller installed, curl, sha256sum.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
CACHE="$ROOT/.cache/build"
APPDIR="$ROOT/packaging/appimage/AppDir"
DIST="$ROOT/dist"
VERSION="$(python3 -c 'import aevora_chat; print(aevora_chat.__version__)')"
OUT="$DIST/AevoraChat-${VERSION}-x86_64.AppImage"
DICTS="$CACHE/qtwebengine_dictionaries"

log() { printf '\033[1;34m==>\033[0m %s\n' "$*"; }

mkdir -p "$CACHE" "$DIST" "$DICTS"
rm -rf "$APPDIR" "$ROOT/build/pyinstaller"

# --- spellcheck dictionaries (Chromium's own .bdic files) -----------------------
# language code -> file name on Chrome's dictionary server
declare -A DICT_FILES=( [en-GB]=en-gb-10-1.bdic [en-US]=en-us-10-1.bdic [pt-PT]=pt-pt-3-0.bdic )
# NO_SPELLCHECK=1 builds without dictionaries (only for offline test builds; never released).
if [[ "${NO_SPELLCHECK:-0}" == "1" ]]; then
  log "WARNING: building WITHOUT spellcheck dictionaries (NO_SPELLCHECK=1)"
  DICT_FILES=()
fi
for lang in "${!DICT_FILES[@]}"; do
  if [[ ! -s "$DICTS/$lang.bdic" ]]; then
    log "Downloading spellcheck dictionary $lang"
    curl -fsSL -o "$DICTS/$lang.bdic" \
      "https://redirector.gvt1.com/edgedl/chrome/dict/${DICT_FILES[$lang]}"
  fi
  # every .bdic starts with the magic "BDic"
  [[ "$(head -c 4 "$DICTS/$lang.bdic")" == "BDic" ]] \
    || { echo "$lang.bdic is not a Chromium dictionary" >&2; rm -f "$DICTS/$lang.bdic"; exit 1; }
done

# --- appimagetool --------------------------------------------------------------
TOOL="$CACHE/appimagetool-x86_64.AppImage"
if [[ ! -x "$TOOL" ]]; then
  log "Downloading appimagetool"
  curl -fsSL -o "$TOOL" \
    https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage
  chmod +x "$TOOL"
fi

# --- freeze the app ---------------------------------------------------------------
log "Freezing Aevora Chat ${VERSION} with PyInstaller"
python3 -m PyInstaller --noconfirm --clean --log-level WARN \
  --name aevora-chat \
  --onedir \
  --distpath "$ROOT/build/pyinstaller/dist" \
  --workpath "$ROOT/build/pyinstaller/work" \
  --specpath "$ROOT/build/pyinstaller" \
  --add-data "$ROOT/src/aevora_chat/resources:aevora_chat/resources" \
  --add-data "$DICTS:qtwebengine_dictionaries" \
  --exclude-module tkinter \
  "$ROOT/packaging/entry.py"

BUNDLE="$ROOT/build/pyinstaller/dist/aevora-chat"
find "$BUNDLE" -name 'QtWebEngineProcess' -type f | grep -q . \
  || { echo "QtWebEngineProcess missing from the bundle" >&2; exit 1; }

# --- assemble AppDir ----------------------------------------------------------------
log "Assembling AppDir"
mkdir -p "$APPDIR/usr/lib" "$APPDIR/usr/share/applications" \
  "$APPDIR/usr/share/icons/hicolor/scalable/apps"
cp -a "$BUNDLE" "$APPDIR/usr/lib/aevora-chat"
# Keep only what pip's PySide6 wheels and Python themselves bring; every other library
# comes from the desktop, exactly as when Qt is installed with pip. PyInstaller copies
# general system libraries from the build machine (Ubuntu 22.04: libstdc++, Mesa's libgbm,
# glib, NSS, SELinux, systemd, X11...). On newer distributions they clash with the
# desktop's own copies and drivers: v0.1.0 aborted on Fedora 45 because its Intel driver
# needs a newer libstdc++, then segfaulted at start with the rest still bundled.
LIBROOT="$APPDIR/usr/lib/aevora-chat/_internal"
KEEP_RE='^(libpython3[.0-9]*\.so.*|libssl\.so.*|libcrypto\.so.*|libffi\.so.*|libsqlite3\.so.*|libbz2\.so.*|liblzma\.so.*|libmpdec\.so.*|libuuid\.so.*'
# xcb helpers Qt's X11 plugin needs that minimal desktops may lack (graphics drivers never load them)
KEEP_RE+='|libxcb-(cursor|icccm|image|keysyms|render-util|util)\.so.*|libxkbcommon-x11\.so.*)$'
removed=0
while IFS= read -r -d '' lib; do
  name="$(basename "$lib")"
  [[ "$name" =~ $KEEP_RE ]] && continue
  rm -f "$lib"
  removed=$((removed + 1))
done < <(find "$LIBROOT" -maxdepth 1 -type f -name 'lib*.so*' -print0)
rm -f "$LIBROOT"/*.chk  # NSS self-check files of the removed NSS libraries
# PyInstaller's QtWebEngine hook also copies NSS's loadable modules; the desktop's NSS must
# load its own (mixing NSS versions crashes Chromium's certificate store).
rm -rf "$LIBROOT/nss"
log "Removed $removed build-machine libraries; the desktop provides them"
for pattern in 'libstdc++.so*' 'libgcc_s.so*' 'libgbm.so*' 'libglib-2.0.so*' 'libselinux.so*' 'libnss3.so*'; do
  if [[ -n "$(find "$LIBROOT" -maxdepth 1 -name "$pattern" -print -quit)" ]]; then
    echo "$pattern is still bundled; it clashes with the desktop's own copy" >&2
    exit 1
  fi
done
# Nothing of the build machine may hide deeper in the bundle either.
stray="$(find "$LIBROOT" -mindepth 2 -type f -name 'lib*.so*' ! -path '*/PySide6/*' ! -path '*/shiboken6/*' -print -quit)"
[[ -z "$stray" ]] || { echo "unexpected bundled library: $stray" >&2; exit 1; }
cp "$ROOT/packaging/appimage/AppRun" "$APPDIR/AppRun"
cp "$ROOT/packaging/appimage/aevora-chat.desktop" "$APPDIR/aevora-chat.desktop"
cp "$ROOT/packaging/appimage/aevora-chat.desktop" "$APPDIR/usr/share/applications/"
cp "$ROOT/src/aevora_chat/resources/aevora-chat.svg" "$APPDIR/aevora-chat.svg"
cp "$ROOT/src/aevora_chat/resources/aevora-chat.svg" \
  "$APPDIR/usr/share/icons/hicolor/scalable/apps/aevora-chat.svg"
cp "$ROOT/src/aevora_chat/resources/aevora-chat.png" "$APPDIR/aevora-chat.png"
ln -sf aevora-chat.png "$APPDIR/.DirIcon"
chmod +x "$APPDIR/AppRun"

# --- build the AppImage ---------------------------------------------------------------
log "Building $OUT"
ARCH=x86_64 "$TOOL" --appimage-extract-and-run --no-appstream "$APPDIR" "$OUT" >/dev/null
(cd "$DIST" && sha256sum "$(basename "$OUT")" > SHA256SUMS)
log "Done: $OUT"
cat "$DIST/SHA256SUMS"
