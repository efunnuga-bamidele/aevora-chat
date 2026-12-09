"""Application start-up: single instance, sandbox check, tray, badges, updates."""

from __future__ import annotations

import logging
import os
import sys
import threading
from importlib import resources
from pathlib import Path

# The web engine must be imported before QApplication is created.
from PySide6 import QtWebEngineWidgets  # noqa: F401
from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtGui import QIcon
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QMessageBox, QSystemTrayIcon

from aevora_chat import APP_ID, APP_NAME, __version__, updater
from aevora_chat.config import AppConfig
from aevora_chat.desktop import DESKTOP_ID, ensure_desktop_entry, set_autostart
from aevora_chat.gui.badge import set_dock_count
from aevora_chat.gui.main_window import MainWindow
from aevora_chat.gui.tray import Tray
from aevora_chat.sandbox import disable_sandbox_env, running_as_root, userns_blocked

log = logging.getLogger(__name__)
INSTANCE_KEY = f"{APP_ID}-gui"


def app_icon() -> QIcon:
    path = resources.files("aevora_chat") / "resources" / "aevora-chat.svg"
    return QIcon(str(path))


def _set_dictionaries_path() -> None:
    frozen = getattr(sys, "_MEIPASS", None)
    if frozen and "QTWEBENGINE_DICTIONARIES_PATH" not in os.environ:
        folder = Path(frozen) / "qtwebengine_dictionaries"
        if folder.is_dir():
            os.environ["QTWEBENGINE_DICTIONARIES_PATH"] = str(folder)


def _already_running() -> bool:
    sock = QLocalSocket()
    sock.connectToServer(INSTANCE_KEY)
    if sock.waitForConnected(300):
        sock.write(b"show")
        sock.flush()
        sock.waitForBytesWritten(300)
        return True
    return False


def _sandbox_ok(cfg: AppConfig) -> bool:
    """Returns False if the user chose to quit instead of running without the sandbox."""
    if os.environ.get("QTWEBENGINE_DISABLE_SANDBOX") == "1":
        return True  # the user (or a test) already chose to run without it
    if running_as_root():
        disable_sandbox_env()  # Chromium cannot sandbox as root
        return True
    if not userns_blocked():
        return True
    if cfg.allow_no_sandbox:
        disable_sandbox_env()
        return True
    box = QMessageBox(
        QMessageBox.Icon.Warning,
        APP_NAME,
        "Your system blocks the security sandbox that the built-in web engine "
        "normally uses (unprivileged user namespaces are restricted).",
    )
    box.setInformativeText(
        "You can run without the sandbox. WhatsApp Web is the only site Aevora Chat opens, "
        "but the sandbox adds protection if that site were ever compromised.\n\n"
        "To keep the sandbox instead, an administrator can run:\n"
        "sudo sysctl -w kernel.apparmor_restrict_unprivileged_userns=0"
    )
    run = box.addButton("Run without sandbox", QMessageBox.ButtonRole.AcceptRole)
    box.addButton("Quit", QMessageBox.ButtonRole.RejectRole)
    box.exec()
    if box.clickedButton() is not run:
        return False
    cfg.allow_no_sandbox = True
    cfg.save()
    disable_sandbox_env()
    return True


class _Updates(QObject):
    installed = Signal(str)


def _auto_update(notify: _Updates) -> None:
    def work() -> None:
        try:
            release = updater.check_latest()
            if release and updater.running_appimage() and release.appimage_url:
                updater.install_update(release)
                notify.installed.emit(release.version)
        except Exception as exc:  # never disturb the user over a failed check
            log.info("update check failed: %s", exc)

    threading.Thread(target=work, daemon=True).start()


def run_gui(minimised: bool = False) -> int:
    logging.basicConfig(level=logging.INFO)
    _set_dictionaries_path()
    if ensure_desktop_entry():
        QApplication.setDesktopFileName(DESKTOP_ID)
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(__version__)
    app.setQuitOnLastWindowClosed(False)

    if _already_running():
        return 0
    QLocalServer.removeServer(INSTANCE_KEY)
    instance = QLocalServer()
    instance.listen(INSTANCE_KEY)

    cfg = AppConfig.load()
    if not _sandbox_ok(cfg):
        return 1

    icon = app_icon()
    app.setWindowIcon(icon)
    window = MainWindow(cfg, lambda c: c.save(), icon)

    def sync_autostart() -> None:
        try:
            set_autostart(window.cfg.start_on_login)
        except OSError as exc:
            log.warning("could not update start-on-login: %s", exc)

    window.settings_saved = sync_autostart  # type: ignore[method-assign]
    sync_autostart()

    def second_launch() -> None:
        instance.nextPendingConnection()
        window.show_and_raise()

    instance.newConnection.connect(second_launch)

    def quit_app() -> None:
        window.quitting = True
        window.close()
        app.quit()

    tray: Tray | None = None
    last_notified: list[str] = []
    if QSystemTrayIcon.isSystemTrayAvailable():
        tray = Tray(icon, window.show_and_raise, window.lock, quit_app)
        tray.show()
        window.has_tray = True

        def on_notify(account_id: str, title: str, body: str) -> None:
            last_notified[:] = [account_id]
            tray.showMessage(title, body, icon, 6000)

        def on_click() -> None:
            if last_notified:
                window.open_from_notification(last_notified[0])
            else:
                window.show_and_raise()

        window.notify.connect(on_notify)
        tray.messageClicked.connect(on_click)

    def on_unread(total: int) -> None:
        if tray:
            tray.set_unread(total)
        set_dock_count(total)

    window.unread_changed.connect(on_unread)

    if minimised and tray:
        window.hide()
    else:
        window.show_and_raise()

    updates = _Updates()
    if tray:
        updates.installed.connect(
            lambda v: tray.showMessage(
                APP_NAME,
                f"Version {v} is installed. It will be used the next time you start {APP_NAME}.",
                icon,
                8000,
            )
        )
    if cfg.check_updates and updater.running_appimage():
        QTimer.singleShot(8000, lambda: _auto_update(updates))

    app.aboutToQuit.connect(window.shutdown)
    code = app.exec()
    return int(code)
