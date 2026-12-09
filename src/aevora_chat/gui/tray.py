"""Tray icon with the total unread count and quick actions."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QColor, QFont, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from aevora_chat import APP_NAME
from aevora_chat.web_rules import badge_text


def tray_icon(base: QIcon, unread: int) -> QIcon:
    pix = base.pixmap(64, 64)
    text = badge_text(unread)
    if not text:
        return QIcon(pix)
    out = QPixmap(pix)
    p = QPainter(out)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setBrush(QColor("#e53935"))
    p.setPen(QColor("white"))
    p.drawEllipse(30, 0, 34, 34)
    font = QFont()
    font.setBold(True)
    font.setPixelSize(18 if len(text) < 3 else 13)
    p.setFont(font)
    p.drawText(30, 0, 34, 34, Qt.AlignmentFlag.AlignCenter, text)
    p.end()
    return QIcon(out)


class Tray(QSystemTrayIcon):
    def __init__(
        self,
        base: QIcon,
        show_window: Callable[[], None],
        lock_now: Callable[[], None],
        quit_app: Callable[[], None],
    ) -> None:
        super().__init__(base)
        self._base = base
        self.setToolTip(APP_NAME)
        menu = QMenu()
        self.status = QAction("No unread messages", menu)
        self.status.setEnabled(False)
        menu.addAction(self.status)
        menu.addSeparator()
        for text, fn in ((f"Open {APP_NAME}", show_window), ("Lock now", lock_now)):
            act = QAction(text, menu)
            act.triggered.connect(fn)
            menu.addAction(act)
        menu.addSeparator()
        quit_act = QAction("Quit", menu)
        quit_act.triggered.connect(quit_app)
        menu.addAction(quit_act)
        self.setContextMenu(menu)
        self._menu = menu

        def on_activated(reason: QSystemTrayIcon.ActivationReason) -> None:
            if reason == QSystemTrayIcon.ActivationReason.Trigger:
                show_window()

        self.activated.connect(on_activated)

    def set_unread(self, total: int) -> None:
        self.setIcon(tray_icon(self._base, total))
        text = "No unread messages" if total == 0 else f"{total} unread chat(s)"
        self.status.setText(text)
        self.setToolTip(f"{APP_NAME} — {text}")
