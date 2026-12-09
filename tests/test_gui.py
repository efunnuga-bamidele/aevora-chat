from __future__ import annotations

from typing import Any

import pytest

pytest.importorskip("PySide6.QtWebEngineWidgets")

from PySide6.QtGui import QIcon

from aevora_chat.config import Account, AppConfig
from aevora_chat.gui.main_window import MainWindow
from aevora_chat.lock import hash_secret


def make_window(qtbot: Any, cfg: AppConfig) -> MainWindow:
    saved: list[AppConfig] = []
    win = MainWindow(cfg, saved.append, QIcon())
    qtbot.addWidget(win, before_close_func=lambda w: w.shutdown())
    return win


def test_window_with_accounts_counts_unread(qtbot: Any) -> None:
    cfg = AppConfig(accounts=[Account("Personal"), Account("Work", muted=True)])
    win = make_window(qtbot, cfg)
    totals: list[int] = []
    win.unread_changed.connect(totals.append)
    a, b = cfg.accounts
    win._title_changed(a.id, "(4) WhatsApp")
    win._title_changed(b.id, "(9) WhatsApp")  # muted: not counted
    assert win.total_unread() == 4
    assert totals[-1] == 4
    win.show_account(b.id)
    assert "Work" in win.windowTitle()


def test_lock_and_unlock(qtbot: Any) -> None:
    cfg = AppConfig(accounts=[Account("Personal")])
    cfg.lock.enabled = True
    cfg.lock.pin_hash = hash_secret("2468")
    win = make_window(qtbot, cfg)
    assert win.locked  # lock on start
    win.lock_screen.entry.setText("0000")
    win.lock_screen.try_unlock()
    assert win.locked
    win.lock_screen.entry.setText("2468")
    win.lock_screen.try_unlock()
    assert not win.locked


def test_welcome_when_no_accounts(qtbot: Any) -> None:
    win = make_window(qtbot, AppConfig())
    assert win.views.currentWidget() is win.welcome


def test_input_on_the_window_counts_as_activity(qtbot: Any) -> None:
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QKeyEvent
    from PySide6.QtWidgets import QApplication

    win = make_window(qtbot, AppConfig(accounts=[Account("Personal")]))
    now = [1000.0]
    win.idle.clock = lambda: now[0]
    win.idle.touch()
    now[0] += 3600
    assert win.idle.should_lock(10)
    handle = win.windowHandle()
    assert handle is not None
    key = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_A, Qt.KeyboardModifier.NoModifier, "a")
    QApplication.sendEvent(handle, key)
    assert not win.idle.should_lock(10)
