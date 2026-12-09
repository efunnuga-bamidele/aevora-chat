"""Full-window lock: nothing of the chats is visible until the PIN/password is right."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget

from aevora_chat.lock import Backoff, verify_secret


class LockScreen(QWidget):
    unlocked = Signal()

    def __init__(self, icon: QIcon) -> None:
        super().__init__()
        self._hash = ""
        self.backoff = Backoff()
        logo = QLabel()
        logo.setPixmap(icon.pixmap(96, 96))
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title = QLabel("<h2>Aevora Chat is locked</h2>")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.entry = QLineEdit()
        self.entry.setEchoMode(QLineEdit.EchoMode.Password)
        self.entry.setPlaceholderText("PIN or password")
        self.entry.setFixedWidth(260)
        self.entry.returnPressed.connect(self.try_unlock)
        self.button = QPushButton("Unlock")
        self.button.setFixedWidth(260)
        self.button.clicked.connect(self.try_unlock)
        self.message = QLabel()
        self.message.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.message.setStyleSheet("color: #e53935;")

        layout = QVBoxLayout(self)
        layout.addStretch(1)
        for w in (logo, title, self.entry, self.button, self.message):
            layout.addWidget(w, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addStretch(2)

        self._tick = QTimer(self)
        self._tick.setInterval(500)
        self._tick.timeout.connect(self._update_wait)

    def arm(self, pin_hash: str) -> None:
        self._hash = pin_hash
        self.entry.clear()
        self.message.clear()
        self.entry.setFocus()
        self._update_wait()

    def try_unlock(self) -> None:
        if self.backoff.wait_seconds() > 0:
            return
        secret = self.entry.text()
        self.entry.clear()
        if self._hash and verify_secret(secret, self._hash):
            self.backoff.reset()
            self.message.clear()
            self.unlocked.emit()
            return
        self.backoff.fail()
        self.message.setText("That isn't right. Please try again.")
        self._update_wait()

    def _update_wait(self) -> None:
        wait = self.backoff.wait_seconds()
        blocked = wait > 0
        self.entry.setEnabled(not blocked)
        self.button.setEnabled(not blocked)
        if blocked:
            self.message.setText(f"Too many tries. Please wait {int(wait) + 1} s.")
            if not self._tick.isActive():
                self._tick.start()
        elif self._tick.isActive():
            self._tick.stop()
            self.message.clear()
            self.entry.setFocus()
