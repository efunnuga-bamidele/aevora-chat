"""Main window: account sidebar + one WhatsApp view per account, behind an optional lock."""

from __future__ import annotations

import logging
import os
import shutil
from collections.abc import Callable
from dataclasses import dataclass

import shiboken6
from PySide6.QtCore import QEvent, QObject, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QCloseEvent, QIcon, QKeySequence, QShortcut
from PySide6.QtWebEngineCore import QWebEngineNotification
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from aevora_chat import APP_NAME, __version__
from aevora_chat.config import MAX_ACCOUNTS, Account, AppConfig, Theme
from aevora_chat.gui.lock_screen import LockScreen
from aevora_chat.gui.settings_dialog import SettingsDialog
from aevora_chat.gui.sidebar import Sidebar
from aevora_chat.lock import IdleTracker
from aevora_chat.web.page import WhatsAppPage
from aevora_chat.web.profile import AccountProfile, profile_dir
from aevora_chat.web_rules import WHATSAPP_URL, parse_unread

log = logging.getLogger(__name__)
ZOOM_STEP = 0.1
MAX_KEPT_NOTIFICATIONS = 20


def start_url() -> str:
    return os.environ.get("AEVORA_CHAT_START_URL", WHATSAPP_URL)


@dataclass
class _Slot:
    account: Account
    profile: AccountProfile
    page: WhatsAppPage
    view: QWebEngineView
    unread: int = 0


class MainWindow(QMainWindow):
    unread_changed = Signal(int)
    notify = Signal(str, str, str)  # account id, title, body

    def __init__(
        self, cfg: AppConfig, save_config: Callable[[AppConfig], None], icon: QIcon
    ) -> None:
        super().__init__()
        self.cfg = cfg
        self._save = save_config
        self.has_tray = False
        self.quitting = False
        self._slots: dict[str, _Slot] = {}
        self._current: str | None = None
        self._notifications: list[tuple[str, QWebEngineNotification]] = []
        self.locked = False
        self.idle = IdleTracker()

        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(icon)
        self.resize(1200, 780)

        self.sidebar = Sidebar()
        self.views = QStackedWidget()
        self.welcome = self._make_welcome()
        self.views.addWidget(self.welcome)
        content = QWidget()
        row = QHBoxLayout(content)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        row.addWidget(self.sidebar)
        row.addWidget(self.views, 1)

        self.lock_screen = LockScreen(icon)
        self.root = QStackedWidget()
        self.root.addWidget(content)
        self.root.addWidget(self.lock_screen)
        self.setCentralWidget(self.root)

        s = self.sidebar
        s.account_selected.connect(self.show_account)
        s.add_requested.connect(self.add_account)
        s.settings_requested.connect(self.open_settings)
        s.lock_requested.connect(self.lock)
        s.rename_requested.connect(self.rename_account)
        s.mute_toggled.connect(self.toggle_mute)
        s.remove_requested.connect(self.remove_account)
        self.lock_screen.unlocked.connect(self.unlock)

        def shortcut(keys: QKeySequence | str, fn: Callable[[], None]) -> None:
            sc = QShortcut(QKeySequence(keys), self)
            sc.activated.connect(fn)

        for i in range(9):
            shortcut(f"Ctrl+{i + 1}", lambda i=i: self._nth(i))  # type: ignore[misc]
        shortcut("Ctrl+L", self.lock)
        shortcut("Ctrl+,", self.open_settings)
        shortcut(QKeySequence(QKeySequence.StandardKey.ZoomIn), lambda: self._zoom(ZOOM_STEP))
        shortcut("Ctrl+=", lambda: self._zoom(ZOOM_STEP))
        shortcut(QKeySequence(QKeySequence.StandardKey.ZoomOut), lambda: self._zoom(-ZOOM_STEP))
        shortcut("Ctrl+0", lambda: self._zoom(None))

        self._idle_timer = QTimer(self)
        self._idle_timer.setInterval(15_000)
        self._idle_timer.timeout.connect(self._check_idle)
        self._idle_timer.start()

        for a in cfg.accounts:
            self._create_slot(a)
        self._refresh_sidebar()
        if cfg.accounts:
            self.show_account(cfg.accounts[0].id)
        self.apply_theme()
        # Idle tracking: watch only this window's own QWindow, which receives all of the
        # user's keyboard and mouse input. Never filter the whole QApplication from Python:
        # PySide then wraps every QObject an event goes to, including web-engine objects
        # being torn down, and the app segfaults on start (v0.1.0).
        self.winId()  # creates the native window so windowHandle() exists
        handle = self.windowHandle()
        if handle is not None:
            handle.installEventFilter(self)
        if cfg.lock.enabled and cfg.lock.pin_hash and cfg.lock.lock_on_start:
            self.lock()

    # ---- building blocks ----------------------------------------------------
    def _make_welcome(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.addStretch(1)
        title = QLabel(f"<h2>Welcome to {APP_NAME}</h2>")
        text = QLabel(
            "Add your WhatsApp number, then scan the QR code with WhatsApp on your "
            "phone:<br>Settings → Linked devices → Link a device."
        )
        text.setWordWrap(True)
        btn = QPushButton("Add your first WhatsApp account")
        btn.clicked.connect(self.add_account)
        note = QLabel(
            f"<small>{APP_NAME} {__version__} · unofficial app for WhatsApp Web, "
            "not affiliated with WhatsApp or Meta.</small>"
        )
        for label in (title, text, note):
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        for x in (title, text, btn, note):
            lay.addWidget(x, 0, Qt.AlignmentFlag.AlignHCenter)
        lay.addStretch(2)
        return w

    def _create_slot(self, account: Account) -> _Slot:
        profile = AccountProfile(account, lambda: self.cfg, self._present_notification, self)
        profile.download_finished.connect(self._download_done)
        profile.download_failed.connect(
            lambda _aid, name: self.statusBar().showMessage(f"Download failed: {name}", 8000)
        )
        page = WhatsAppPage(profile.profile, self)
        view = QWebEngineView()
        view.setPage(page)
        view.setZoomFactor(account.zoom)
        page.titleChanged.connect(lambda t, aid=account.id: self._title_changed(aid, t))
        page.loadFinished.connect(lambda _ok, aid=account.id: self._apply_blur(aid))
        page.setUrl(QUrl(start_url()))
        self.views.addWidget(view)
        slot = _Slot(account, profile, page, view)
        self._slots[account.id] = slot
        return slot

    def _refresh_sidebar(self) -> None:
        unread = {aid: s.unread for aid, s in self._slots.items()}
        self.sidebar.set_accounts(self.cfg.accounts, unread, self._current)
        self.sidebar.add_btn.setEnabled(len(self.cfg.accounts) < MAX_ACCOUNTS)
        self.sidebar.lock_btn.setEnabled(bool(self.cfg.lock.enabled and self.cfg.lock.pin_hash))
        if not self.cfg.accounts:
            self.views.setCurrentWidget(self.welcome)

    # ---- accounts -----------------------------------------------------------------
    def show_account(self, account_id: str) -> None:
        slot = self._slots.get(account_id)
        if slot is None:
            return
        self._current = account_id
        self.views.setCurrentWidget(slot.view)
        self.sidebar.select(account_id)
        self.setWindowTitle(f"{slot.account.name} — {APP_NAME}")

    def _nth(self, index: int) -> None:
        if index < len(self.cfg.accounts):
            self.show_account(self.cfg.accounts[index].id)

    def add_account(self) -> None:
        if len(self.cfg.accounts) >= MAX_ACCOUNTS:
            return
        default = "Personal" if not self.cfg.accounts else "Work"
        name, ok = QInputDialog.getText(
            self, "Add account", "Name for this WhatsApp account:", text=default
        )
        name = name.strip()
        if not ok or not name:
            return
        if any(a.name.lower() == name.lower() for a in self.cfg.accounts):
            QMessageBox.information(self, APP_NAME, "You already have an account with that name.")
            return
        account = Account(name=name, colour=self.cfg.next_colour())
        self.cfg.accounts.append(account)
        self._save(self.cfg)
        self._create_slot(account)
        self._refresh_sidebar()
        self.show_account(account.id)

    def rename_account(self, account_id: str) -> None:
        slot = self._slots[account_id]
        name, ok = QInputDialog.getText(self, "Rename", "New name:", text=slot.account.name)
        if ok and name.strip():
            slot.account.name = name.strip()
            self._save(self.cfg)
            self._refresh_sidebar()

    def toggle_mute(self, account_id: str) -> None:
        slot = self._slots[account_id]
        slot.account.muted = not slot.account.muted
        self._save(self.cfg)
        self.sidebar.update_badge(slot.account, slot.unread)

    def remove_account(self, account_id: str) -> None:
        slot = self._slots[account_id]
        answer = QMessageBox.question(
            self,
            "Remove account",
            f"Remove <b>{slot.account.name}</b> from {APP_NAME}?<br><br>This signs this computer "
            "out and deletes its local data. Your chats stay on your phone and in WhatsApp.",
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self._release(slot)
        del self._slots[account_id]
        self.cfg.accounts = [a for a in self.cfg.accounts if a.id != account_id]
        self._save(self.cfg)
        folder = profile_dir(account_id)
        # delete the profile's files once Qt has released them
        QTimer.singleShot(1500, lambda: shutil.rmtree(folder, ignore_errors=True))
        self._current = None
        self._refresh_sidebar()
        if self.cfg.accounts:
            self.show_account(self.cfg.accounts[0].id)
        self._emit_total()

    def _release(self, slot: _Slot) -> None:
        """A web page must be deleted before its profile, or Chromium may crash."""
        self.views.removeWidget(slot.view)
        slot.view.setPage(None)  # type: ignore[arg-type]
        for obj in (slot.page, slot.view, slot.profile):
            if shiboken6.isValid(obj):
                shiboken6.delete(obj)

    def shutdown(self) -> None:
        for slot in list(self._slots.values()):
            self._release(slot)
        self._slots.clear()

    def _zoom(self, delta: float | None) -> None:
        slot = self._slots.get(self._current or "")
        if slot is None:
            return
        z = 1.0 if delta is None else round(min(3.0, max(0.5, slot.account.zoom + delta)), 2)
        slot.account.zoom = z
        slot.view.setZoomFactor(z)
        self._save(self.cfg)
        self.statusBar().showMessage(f"Zoom {int(z * 100)}%", 2000)

    # ---- unread & notifications ---------------------------------------------------
    def _title_changed(self, account_id: str, title: str) -> None:
        slot = self._slots.get(account_id)
        if slot is None:
            return
        count = parse_unread(title)
        if count != slot.unread:
            slot.unread = count
            self.sidebar.update_badge(slot.account, count)
            self._emit_total()

    def total_unread(self) -> int:
        return sum(s.unread for s in self._slots.values() if not s.account.muted)

    def _emit_total(self) -> None:
        self.unread_changed.emit(self.total_unread())

    def _present_notification(self, account_id: str, n: QWebEngineNotification) -> None:
        slot = self._slots.get(account_id)
        n.show()
        self._notifications = [
            *self._notifications[-(MAX_KEPT_NOTIFICATIONS - 1) :],
            (account_id, n),
        ]
        if slot is None or slot.account.muted or not self.cfg.notifications.enabled:
            return
        private = self.locked or not self.cfg.notifications.show_preview
        title = slot.account.name if private else f"{n.title()} · {slot.account.name}"
        body = "New message" if private else n.message()
        self.notify.emit(account_id, title, body)

    def open_from_notification(self, account_id: str) -> None:
        self.show_and_raise()
        if not self.locked:
            self.show_account(account_id)
        for aid, n in reversed(self._notifications):
            if aid == account_id:
                n.click()
                break

    def _download_done(self, _aid: str, path: str, video: bool) -> None:
        name = os.path.basename(path)
        extra = (
            " — opening in your video player" if video and self.cfg.open_videos_in_player else ""
        )
        self.statusBar().showMessage(f"Saved {name} to {os.path.dirname(path)}{extra}", 8000)

    # ---- lock & privacy ---------------------------------------------------------------
    def lock(self) -> None:
        if not (self.cfg.lock.enabled and self.cfg.lock.pin_hash):
            return
        self.locked = True
        self.root.setCurrentWidget(self.lock_screen)
        self.lock_screen.arm(self.cfg.lock.pin_hash)
        self.setWindowTitle(APP_NAME)

    def unlock(self) -> None:
        self.locked = False
        self.idle.touch()
        self.root.setCurrentIndex(0)
        if self._current:
            self.show_account(self._current)

    def _check_idle(self) -> None:
        lock = self.cfg.lock
        if (
            lock.enabled
            and lock.pin_hash
            and not self.locked
            and self.idle.should_lock(lock.idle_minutes)
        ):
            self.lock()

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        if event.type() in (
            QEvent.Type.KeyPress,
            QEvent.Type.MouseButtonPress,
            QEvent.Type.MouseMove,
            QEvent.Type.Wheel,
        ):
            self.idle.touch()
        return False

    def _apply_blur(self, account_id: str) -> None:
        slot = self._slots.get(account_id)
        if slot is None:
            return
        on = "true" if self.cfg.lock.blur_until_hover else "false"
        slot.page.runJavaScript(f"document.documentElement.classList.toggle('aevora-blur', {on});")

    # ---- settings & theme -------------------------------------------------------------
    def open_settings(self) -> None:
        if self.locked:
            return
        dlg = SettingsDialog(self.cfg, self)
        if dlg.exec():
            self.cfg = dlg.result_config()
            self._save(self.cfg)
            for aid, slot in self._slots.items():
                slot.account = self.cfg.account(aid)
                slot.profile.account = slot.account
                slot.profile.apply_settings()
                self._apply_blur(aid)
            self.apply_theme()
            self._refresh_sidebar()
            self.settings_saved()

    def settings_saved(self) -> None:
        """Hook replaced by the app to update start-on-login."""

    def apply_theme(self) -> None:
        hints = QApplication.styleHints()
        if not hasattr(hints, "setColorScheme"):
            return
        scheme = {
            Theme.LIGHT: Qt.ColorScheme.Light,
            Theme.DARK: Qt.ColorScheme.Dark,
            Theme.SYSTEM: Qt.ColorScheme.Unknown,
        }[self.cfg.theme]
        hints.setColorScheme(scheme)

    # ---- window -----------------------------------------------------------------------
    def show_and_raise(self) -> None:
        self.show()
        self.setWindowState(self.windowState() & ~Qt.WindowState.WindowMinimized)
        self.raise_()
        self.activateWindow()

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.has_tray and self.cfg.close_to_tray and not self.quitting:
            event.ignore()
            self.hide()
            return
        event.accept()
        QApplication.quit()
