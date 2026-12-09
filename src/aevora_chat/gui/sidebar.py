"""Left sidebar: one round button per account with its unread badge, plus actions."""

from __future__ import annotations

from PySide6.QtCore import QPoint, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QListWidget,
    QListWidgetItem,
    QMenu,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from aevora_chat.config import Account
from aevora_chat.web_rules import badge_text

AVATAR = 44


def avatar_icon(account: Account, unread: int, size: int = AVATAR) -> QIcon:
    pix = QPixmap(size, size)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setBrush(QColor(account.colour))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(2, 2, size - 4, size - 4)
    font = QFont()
    font.setBold(True)
    font.setPixelSize(int(size * 0.36))
    p.setFont(font)
    p.setPen(QColor("white"))
    p.drawText(pix.rect(), Qt.AlignmentFlag.AlignCenter, account.initials)
    text = badge_text(unread)
    if text:
        r = int(size * 0.46)
        p.setBrush(QColor("#e53935"))
        p.setPen(QColor("white"))
        p.drawEllipse(size - r, 0, r, r)
        font.setPixelSize(int(r * 0.55) if len(text) < 3 else int(r * 0.42))
        p.setFont(font)
        p.drawText(size - r, 0, r, r, Qt.AlignmentFlag.AlignCenter, text)
    if account.muted:
        p.setPen(QColor("#555"))
        p.setBrush(QColor("#f0f0f0"))
        p.drawEllipse(0, size - 16, 16, 16)
        font.setPixelSize(10)
        p.setFont(font)
        p.drawText(0, size - 16, 16, 16, Qt.AlignmentFlag.AlignCenter, "🔕")
    p.end()
    return QIcon(pix)


class Sidebar(QWidget):
    account_selected = Signal(str)
    add_requested = Signal()
    settings_requested = Signal()
    lock_requested = Signal()
    rename_requested = Signal(str)
    mute_toggled = Signal(str)
    remove_requested = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.setFixedWidth(AVATAR + 24)
        self.list = QListWidget()
        self.list.setIconSize(QSize(AVATAR, AVATAR))
        self.list.setViewMode(QListWidget.ViewMode.IconMode)
        self.list.setFlow(QListWidget.Flow.TopToBottom)
        self.list.setMovement(QListWidget.Movement.Static)
        self.list.setSpacing(4)
        self.list.setFrameShape(QListWidget.Shape.NoFrame)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self._menu)
        self.list.currentItemChanged.connect(self._changed)

        def button(text: str, tip: str) -> QToolButton:
            b = QToolButton()
            b.setText(text)
            b.setToolTip(tip)
            b.setFixedSize(AVATAR, AVATAR)
            b.setAutoRaise(True)
            f = b.font()
            f.setPixelSize(20)
            b.setFont(f)
            return b

        self.add_btn = button("+", "Add a WhatsApp account")
        self.lock_btn = button("🔒", "Lock now")
        self.settings_btn = button("⚙", "Settings")
        self.add_btn.clicked.connect(self.add_requested)
        self.lock_btn.clicked.connect(self.lock_requested)
        self.settings_btn.clicked.connect(self.settings_requested)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 8, 6, 8)
        layout.addWidget(self.list, 1)
        for b in (self.add_btn, self.lock_btn, self.settings_btn):
            layout.addWidget(b, 0, Qt.AlignmentFlag.AlignHCenter)

    def set_accounts(
        self, accounts: list[Account], unread: dict[str, int], current: str | None
    ) -> None:
        self.list.blockSignals(True)
        self.list.clear()
        for i, a in enumerate(accounts):
            item = QListWidgetItem(avatar_icon(a, unread.get(a.id, 0)), "")
            item.setData(Qt.ItemDataRole.UserRole, a.id)
            shortcut = f"  (Ctrl+{i + 1})" if i < 9 else ""
            item.setToolTip(f"{a.name}{shortcut}")
            item.setSizeHint(QSize(AVATAR + 8, AVATAR + 8))
            self.list.addItem(item)
            if a.id == current:
                self.list.setCurrentItem(item)
        self.list.blockSignals(False)
        self.lock_btn.setVisible(True)

    def update_badge(self, account: Account, unread: int) -> None:
        for i in range(self.list.count()):
            item = self.list.item(i)
            if item.data(Qt.ItemDataRole.UserRole) == account.id:
                item.setIcon(avatar_icon(account, unread))

    def select(self, account_id: str) -> None:
        for i in range(self.list.count()):
            if self.list.item(i).data(Qt.ItemDataRole.UserRole) == account_id:
                self.list.setCurrentRow(i)

    def _changed(self, item: QListWidgetItem | None, _prev: object) -> None:
        if item is not None:
            self.account_selected.emit(str(item.data(Qt.ItemDataRole.UserRole)))

    def _menu(self, pos: QPoint) -> None:
        item = self.list.itemAt(pos)
        if item is None:
            return
        aid = str(item.data(Qt.ItemDataRole.UserRole))
        menu = QMenu(self)
        menu.addAction("Rename…", lambda: self.rename_requested.emit(aid))
        menu.addAction("Mute / unmute notifications", lambda: self.mute_toggled.emit(aid))
        menu.addSeparator()
        menu.addAction("Remove account…", lambda: self.remove_requested.emit(aid))
        menu.exec(self.list.mapToGlobal(pos))
