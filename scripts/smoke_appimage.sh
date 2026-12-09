#!/usr/bin/env bash
# Starts an Aevora Chat AppImage with one account for 25 s without a screen.
# Passes when the app is still running at the end and has created the account's web profile.
# Usage: scripts/smoke_appimage.sh path/to/AevoraChat-x.y.z-x86_64.AppImage
set -uo pipefail

app="$(readlink -f "$1")"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
export HOME="$work" XDG_RUNTIME_DIR="$work/run"
export AEVORA_CHAT_CONFIG_DIR="$work/config" AEVORA_CHAT_DATA_DIR="$work/data"
export QT_QPA_PLATFORM=offscreen AEVORA_CHAT_START_URL=about:blank
export QTWEBENGINE_DISABLE_SANDBOX=1 QTWEBENGINE_CHROMIUM_FLAGS=--disable-gpu
mkdir -p "$AEVORA_CHAT_CONFIG_DIR" "$XDG_RUNTIME_DIR" && chmod 700 "$XDG_RUNTIME_DIR"
printf '[[accounts]]\nname = "Smoke"\n' > "$AEVORA_CHAT_CONFIG_DIR/config.toml"

cd "$work"
"$app" --appimage-extract >/dev/null
timeout --signal=TERM 25 ./squashfs-root/AppRun > "$work/log" 2>&1
code=$?
echo "--- last lines of the app's output"
tail -n 25 "$work/log"
if [[ $code -ne 124 ]]; then
  echo "FAIL: the app stopped by itself (exit $code) instead of running" >&2
  exit 1
fi
if ! compgen -G "$AEVORA_CHAT_DATA_DIR/profiles/*/storage" >/dev/null; then
  echo "FAIL: no web profile was created" >&2
  exit 1
fi
echo "PASS: the app ran for 25 s and opened its web engine"
