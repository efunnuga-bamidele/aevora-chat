"""The WhatsApp page: keeps only WhatsApp inside, grants only the permissions it needs."""

from __future__ import annotations

import logging

from PySide6.QtCore import QObject, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEnginePermission, QWebEngineProfile

from aevora_chat.web_rules import is_whatsapp_origin, opens_externally, stays_inside

log = logging.getLogger(__name__)

# What WhatsApp Web may use: notifications, and the microphone for voice notes.
_ALLOWED = {
    QWebEnginePermission.PermissionType.Notifications,
    QWebEnginePermission.PermissionType.MediaAudioCapture,
}


def open_external(url: QUrl | str) -> None:
    qurl = QUrl(url)
    if opens_externally(qurl.toString()):
        QDesktopServices.openUrl(qurl)


class _ExternalLinkPage(QWebEnginePage):
    """Target for links that WhatsApp opens in a new window: hand them to the browser."""

    def acceptNavigationRequest(
        self, url: QUrl | str, _type: QWebEnginePage.NavigationType, _is_main_frame: bool
    ) -> bool:
        open_external(url)
        self.deleteLater()
        return False


class WhatsAppPage(QWebEnginePage):
    def __init__(self, profile: QWebEngineProfile, parent: QObject | None = None) -> None:
        super().__init__(profile, parent)
        self.permissionRequested.connect(self._on_permission)

    def acceptNavigationRequest(
        self, url: QUrl | str, nav_type: QWebEnginePage.NavigationType, is_main_frame: bool
    ) -> bool:
        if not is_main_frame or stays_inside(QUrl(url).toString()):
            return True
        open_external(url)
        return False

    def createWindow(self, _type: QWebEnginePage.WebWindowType) -> QWebEnginePage:
        return _ExternalLinkPage(self.profile(), self)

    def _on_permission(self, permission: QWebEnginePermission) -> None:
        origin = permission.origin().toString()
        kind = permission.permissionType()
        if kind in _ALLOWED and is_whatsapp_origin(origin):
            permission.grant()
        else:
            log.info("denied %s for %s", kind, origin)
            permission.deny()

    def javaScriptConsoleMessage(self, *args: object) -> None:
        return
