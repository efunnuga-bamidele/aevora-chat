"""Runs the real app (python -m aevora_chat) for a few seconds with one account.

The unit tests build the window directly; this one goes through run_gui and the Qt event
loop, where v0.1.0 segfaulted on start (an application-wide Python event filter).
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("PySide6.QtWebEngineWidgets")

RUN_SECONDS = 12


def test_app_keeps_running_with_an_account(tmp_path: Path) -> None:
    config = tmp_path / "cfg"
    config.mkdir()
    (config / "config.toml").write_text('[[accounts]]\nname = "Smoke"\n')
    runtime = tmp_path / "run"
    runtime.mkdir(mode=0o700)
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("AEVORA_CHAT_", "XDG_", "APPIMAGE"))
    }
    env.update(
        HOME=str(tmp_path),
        XDG_RUNTIME_DIR=str(runtime),
        AEVORA_CHAT_CONFIG_DIR=str(config),
        AEVORA_CHAT_DATA_DIR=str(tmp_path / "data"),
        AEVORA_CHAT_START_URL="about:blank",
        QT_QPA_PLATFORM="offscreen",
        QTWEBENGINE_DISABLE_SANDBOX="1",
    )
    proc = subprocess.Popen(
        [sys.executable, "-m", "aevora_chat"],
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    try:
        out, _ = proc.communicate(timeout=RUN_SECONDS)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.communicate()
        assert list((tmp_path / "data" / "profiles").glob("*/storage")), "no web profile made"
        return
    pytest.fail(f"app exited with {proc.returncode}:\n{out.decode(errors='replace')[-3000:]}")
