"""Unread count on the dock/taskbar icon (Unity LauncherEntry D-Bus API, used by KDE,
Dash-to-Dock, Plank and others). Best effort: silently does nothing without a session bus."""

from __future__ import annotations

import logging

from PySide6.QtDBus import QDBusConnection, QDBusMessage

from aevora_chat.desktop import DESKTOP_ID

log = logging.getLogger(__name__)
OBJECT_PATH = "/com/aevora/chat/launcher"
INTERFACE = "com.canonical.Unity.LauncherEntry"


def set_dock_count(count: int) -> bool:
    bus = QDBusConnection.sessionBus()
    if not bus.isConnected():
        return False
    msg = QDBusMessage.createSignal(OBJECT_PATH, INTERFACE, "Update")
    msg.setArguments(
        [
            f"application://{DESKTOP_ID}.desktop",
            {"count": max(0, count), "count-visible": count > 0},
        ]
    )
    ok = bus.send(msg)
    if not ok:
        log.debug("could not send launcher badge update")
    return bool(ok)
