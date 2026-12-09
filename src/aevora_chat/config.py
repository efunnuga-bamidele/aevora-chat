"""Settings in one ``config.toml``: general options, notifications, lock and accounts."""

from __future__ import annotations

import os
import tomllib
import uuid
from dataclasses import asdict, dataclass, field, fields
from enum import StrEnum
from pathlib import Path
from typing import Any

import tomli_w

ACCOUNT_COLOURS = ["#25a35a", "#2d7ff9", "#e67e22", "#8e44ad", "#c0392b", "#16a085", "#d35400"]
SPELLCHECK_LANGS = {"en-GB": "English (UK)", "en-US": "English (US)", "pt-PT": "Portuguese"}
MAX_ACCOUNTS = 9


class Theme(StrEnum):
    SYSTEM = "system"
    LIGHT = "light"
    DARK = "dark"


def _xdg(var: str, default: str) -> Path:
    value = os.environ.get(var)
    return Path(value) if value else Path.home() / default


def config_dir() -> Path:
    override = os.environ.get("AEVORA_CHAT_CONFIG_DIR")
    return Path(override) if override else _xdg("XDG_CONFIG_HOME", ".config") / "aevora-chat"


def data_dir() -> Path:
    override = os.environ.get("AEVORA_CHAT_DATA_DIR")
    return Path(override) if override else _xdg("XDG_DATA_HOME", ".local/share") / "aevora-chat"


def config_path() -> Path:
    return config_dir() / "config.toml"


def default_download_dir() -> Path:
    return Path.home() / "Downloads"


@dataclass
class Account:
    name: str
    colour: str = ACCOUNT_COLOURS[0]
    zoom: float = 1.0
    muted: bool = False
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])

    @property
    def initials(self) -> str:
        parts = [p for p in self.name.split() if p]
        if not parts:
            return "?"
        if len(parts) == 1:
            return parts[0][:2].upper()
        return (parts[0][0] + parts[-1][0]).upper()


@dataclass
class Notifications:
    enabled: bool = True
    show_preview: bool = True


@dataclass
class Lock:
    enabled: bool = False
    pin_hash: str = ""
    idle_minutes: int = 10
    lock_on_start: bool = True
    blur_until_hover: bool = False


@dataclass
class AppConfig:
    theme: Theme = Theme.SYSTEM
    start_minimised: bool = False
    start_on_login: bool = True
    close_to_tray: bool = True
    open_videos_in_player: bool = True
    download_dir: str = field(default_factory=lambda: str(default_download_dir()))
    spellcheck_langs: list[str] = field(default_factory=lambda: ["en-GB"])
    check_updates: bool = True
    # Set only after the user agrees, when the system blocks the web engine's sandbox.
    allow_no_sandbox: bool = False
    notifications: Notifications = field(default_factory=Notifications)
    lock: Lock = field(default_factory=Lock)
    accounts: list[Account] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.theme = Theme(self.theme)

    def account(self, account_id: str) -> Account:
        for a in self.accounts:
            if a.id == account_id:
                return a
        raise KeyError(account_id)

    def next_colour(self) -> str:
        used = {a.colour for a in self.accounts}
        for c in ACCOUNT_COLOURS:
            if c not in used:
                return c
        return ACCOUNT_COLOURS[len(self.accounts) % len(ACCOUNT_COLOURS)]

    def validate(self) -> list[str]:
        errors: list[str] = []
        if len(self.accounts) > MAX_ACCOUNTS:
            errors.append(f"At most {MAX_ACCOUNTS} accounts are supported.")
        names = [a.name.strip().lower() for a in self.accounts]
        if any(not n for n in names):
            errors.append("Every account needs a name.")
        if len(set(names)) != len(names):
            errors.append("Two accounts have the same name.")
        if any(not 0.5 <= a.zoom <= 3.0 for a in self.accounts):
            errors.append("Zoom must be between 50% and 300%.")
        if self.lock.enabled and not self.lock.pin_hash:
            errors.append("Set a PIN or password before turning the lock on.")
        if not 1 <= self.lock.idle_minutes <= 24 * 60:
            errors.append("Lock after idle must be between 1 minute and 24 hours.")
        unknown = [lang for lang in self.spellcheck_langs if lang not in SPELLCHECK_LANGS]
        if unknown:
            errors.append(f"Unknown spellcheck language: {', '.join(unknown)}")
        if not Path(self.download_dir).expanduser().is_absolute():
            errors.append("The download folder must be a full path.")
        return errors

    # ---- persistence ------------------------------------------------------
    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["theme"] = str(self.theme)
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> AppConfig:
        def pick(klass: type, raw: object) -> dict[str, Any]:
            names = {f.name for f in fields(klass)}
            return {k: v for k, v in (raw or {}).items() if k in names}  # type: ignore[attr-defined]

        top = pick(cls, data)
        top["notifications"] = Notifications(**pick(Notifications, data.get("notifications")))
        top["lock"] = Lock(**pick(Lock, data.get("lock")))
        top["accounts"] = [Account(**pick(Account, a)) for a in data.get("accounts", [])]
        return cls(**top)

    @classmethod
    def load(cls, path: Path | None = None) -> AppConfig:
        path = path or config_path()
        if not path.exists():
            return cls()
        with path.open("rb") as fh:
            return cls.from_dict(tomllib.load(fh))

    def save(self, path: Path | None = None) -> None:
        """Atomic write; private (0600) from the first byte because it holds the PIN hash."""
        path = path or config_path()
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        os.chmod(path.parent, 0o700)
        tmp = path.with_suffix(".toml.tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        try:
            os.fchmod(fd, 0o600)
            os.write(fd, tomli_w.dumps(self.to_dict()).encode())
            os.fsync(fd)
        finally:
            os.close(fd)
        os.replace(tmp, path)
