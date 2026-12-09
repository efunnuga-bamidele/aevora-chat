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
# Libraries the desktop's graphics drivers (Mesa, VA-API) also load must come from the
# desktop itself: the driver is newer than our build machine and needs newer copies.
# Example: Fedora's Intel driver needs CXXABI_1.3.15, which Ubuntu 22.04's libstdc++ lacks,
# so with ours bundled EGL fails and Qt aborts. Every Linux desktop has these libraries,
# always backward compatible (AppImage "excludelist" idea). Fontconfig/freetype/expat:
# a bundled (older) fontconfig cannot parse newer /etc/fonts configs.
HOST_LIBS=(
  'libstdc++.so*' 'libgcc_s.so*' 'libgbm.so*' 'libdrm*.so*' 'libz.so*' 'libzstd.so*'
  'libexpat.so*' 'libfontconfig.so*' 'libfreetype.so*' 'libharfbuzz.so*'
  'libX11.so*' 'libX11-xcb.so*' 'libXext.so*' 'libXfixes.so*' 'libXau.so*' 'libXdmcp.so*'
  'libxcb.so*' 'libxcb-glx.so*' 'libxcb-dri2.so*' 'libxcb-dri3.so*' 'libxcb-present.so*'
  'libxcb-sync.so*' 'libxcb-shm.so*' 'libxcb-xfixes.so*' 'libxcb-randr.so*' 'libxshmfence.so*'
  'libwayland-*.so*' 'libEGL*.so*' 'libGL*.so*' 'libva*.so*' 'libvulkan.so*'
)
LIBROOT="$APPDIR/usr/lib/aevora-chat/_internal"
for pattern in "${HOST_LIBS[@]}"; do
  find "$LIBROOT" -maxdepth 1 -name "$pattern" -print -delete
done
for pattern in 'libstdc++.so*' 'libgcc_s.so*' 'libgbm.so*' 'libz.so*'; do
  if [[ -n "$(find "$LIBROOT" -name "$pattern" -print -quit)" ]]; then
    echo "$pattern is still bundled; it would break the desktop's graphics driver" >&2
    exit 1
  fi
done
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
