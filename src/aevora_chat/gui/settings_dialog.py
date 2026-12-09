"""Settings: appearance, start-up, downloads, spellcheck, notifications, lock, updates."""

from __future__ import annotations

import copy
import threading

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from aevora_chat import __version__, updater
from aevora_chat.config import SPELLCHECK_LANGS, AppConfig, Theme
from aevora_chat.lock import check_secret, hash_secret
from aevora_chat.web.profile import available_languages


class _UpdateSignals(QObject):
    done = Signal(str)


class SettingsDialog(QDialog):
    def __init__(self, cfg: AppConfig, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Aevora Chat settings")
        self.setMinimumWidth(520)
        self.cfg = copy.deepcopy(cfg)

        # appearance & start-up
        self.theme = QComboBox()
        for label, value in (
            ("Follow system", Theme.SYSTEM),
            ("Light", Theme.LIGHT),
            ("Dark", Theme.DARK),
        ):
            self.theme.addItem(label, value)
        self.theme.setCurrentIndex(self.theme.findData(self.cfg.theme))
        self.start_login = QCheckBox("Start Aevora Chat when I log in")
        self.start_login.setChecked(self.cfg.start_on_login)
        self.start_min = QCheckBox("Start minimised to the tray")
        self.start_min.setChecked(self.cfg.start_minimised)
        self.close_tray = QCheckBox("Closing the window keeps it running in the tray")
        self.close_tray.setChecked(self.cfg.close_to_tray)

        # downloads
        self.download_dir = QLineEdit(self.cfg.download_dir)
        browse = QPushButton("Browse…")
        browse.clicked.connect(self._browse)
        dl_row = QHBoxLayout()
        dl_row.addWidget(self.download_dir, 1)
        dl_row.addWidget(browse)
        self.videos = QCheckBox("Open saved videos in my video player")
        self.videos.setChecked(self.cfg.open_videos_in_player)

        # spellcheck
        self.langs: dict[str, QCheckBox] = {}
        installed = set(available_languages(list(SPELLCHECK_LANGS)))
        spell_box = QVBoxLayout()
        for code, label in SPELLCHECK_LANGS.items():
            box = QCheckBox(label if code in installed else f"{label} (dictionary not included)")
            box.setChecked(code in self.cfg.spellcheck_langs)
            box.setEnabled(code in installed)
            self.langs[code] = box
            spell_box.addWidget(box)

        general = QGroupBox("General")
        form = QFormLayout(general)
        form.addRow("Theme", self.theme)
        form.addRow("", self.start_login)
        form.addRow("", self.start_min)
        form.addRow("", self.close_tray)
        form.addRow("Download folder", dl_row)
        form.addRow("", self.videos)
        form.addRow("Spellcheck", spell_box)

        # notifications
        self.notify = QCheckBox("Show desktop notifications")
        self.notify.setChecked(self.cfg.notifications.enabled)
        self.preview = QCheckBox("Show the message text in notifications")
        self.preview.setChecked(self.cfg.notifications.show_preview)
        notif = QGroupBox("Notifications")
        nl = QVBoxLayout(notif)
        nl.addWidget(self.notify)
        nl.addWidget(self.preview)

        # lock
        self.lock_on = QCheckBox("Lock Aevora Chat with a PIN or password")
        self.lock_on.setChecked(self.cfg.lock.enabled)
        self.set_pin = QPushButton("Change PIN…" if self.cfg.lock.pin_hash else "Set PIN…")
        self.set_pin.clicked.connect(self._choose_pin)
        self.idle = QSpinBox()
        self.idle.setRange(1, 24 * 60)
        self.idle.setSuffix(" min idle")
        self.idle.setValue(self.cfg.lock.idle_minutes)
        self.lock_start = QCheckBox("Lock when Aevora Chat starts")
        self.lock_start.setChecked(self.cfg.lock.lock_on_start)
        self.blur = QCheckBox("Blur chats until I hover over them")
        self.blur.setChecked(self.cfg.lock.blur_until_hover)
        lock = QGroupBox("Privacy")
        ll = QFormLayout(lock)
        ll.addRow(self.lock_on, self.set_pin)
        ll.addRow("Lock after", self.idle)
        ll.addRow("", self.lock_start)
        ll.addRow("", self.blur)

        # updates
        self.updates = QCheckBox("Check for updates at start-up")
        self.updates.setChecked(self.cfg.check_updates)
        self.update_label = QLabel(f"Version {__version__}")
        self.update_label.setOpenExternalLinks(True)
        check = QPushButton("Check now")
        check.clicked.connect(self._check_updates)
        up = QGroupBox("Updates")
        ul = QHBoxLayout(up)
        ul.addWidget(self.updates)
        ul.addWidget(self.update_label, 1)
        ul.addWidget(check)

        note = QLabel(
            "<small>Aevora Chat is an unofficial app for WhatsApp Web. It is not "
            "affiliated with WhatsApp or Meta.</small>"
        )
        note.setWordWrap(True)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        for w in (general, notif, lock, up, note):
            layout.addWidget(w)
        layout.addWidget(buttons)

        self._sig = _UpdateSignals()
        self._sig.done.connect(self.update_label.setText)

    def _browse(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Download folder", self.download_dir.text())
        if folder:
            self.download_dir.setText(folder)

    def _choose_pin(self) -> None:
        first, ok = QInputDialog.getText(
            self, "Set PIN", "New PIN or password:", QLineEdit.EchoMode.Password
        )
        if not ok:
            return
        problem = check_secret(first)
        if problem:
            QMessageBox.warning(self, "PIN", problem)
            return
        again, ok = QInputDialog.getText(
            self, "Set PIN", "Type it again:", QLineEdit.EchoMode.Password
        )
        if not ok:
            return
        if again != first:
            QMessageBox.warning(self, "PIN", "The two entries don't match.")
            return
        self.cfg.lock.pin_hash = hash_secret(first)
        self.lock_on.setChecked(True)
        self.set_pin.setText("Change PIN…")

    def _check_updates(self) -> None:
        self.update_label.setText("Checking…")
        sig = self._sig

        def work() -> None:
            try:
                rel = updater.check_latest()
            except updater.UpdateError as exc:
                sig.done.emit(str(exc))
                return
            if rel is None:
                sig.done.emit(f"Version {__version__} — up to date.")
            else:
                sig.done.emit(
                    f'Version {rel.version} is available: <a href="{rel.page_url}">'
                    "download</a> (or restart the AppImage to update)."
                )

        threading.Thread(target=work, daemon=True).start()

    def result_config(self) -> AppConfig:
        c = self.cfg
        c.theme = Theme(self.theme.currentData())
        c.start_on_login = self.start_login.isChecked()
        c.start_minimised = self.start_min.isChecked()
        c.close_to_tray = self.close_tray.isChecked()
        c.download_dir = self.download_dir.text().strip()
        c.open_videos_in_player = self.videos.isChecked()
        c.spellcheck_langs = [code for code, box in self.langs.items() if box.isChecked()]
        c.notifications.enabled = self.notify.isChecked()
        c.notifications.show_preview = self.preview.isChecked()
        c.lock.enabled = self.lock_on.isChecked()
        c.lock.idle_minutes = self.idle.value()
        c.lock.lock_on_start = self.lock_start.isChecked()
        c.lock.blur_until_hover = self.blur.isChecked()
        c.check_updates = self.updates.isChecked()
        return c

    def _accept(self) -> None:
        errors = self.result_config().validate()
        if errors:
            QMessageBox.warning(self, "Settings", "\n".join(errors))
            return
        self.accept()
