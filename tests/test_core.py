from __future__ import annotations

import stat
from pathlib import Path

import pytest

from aevora_chat import desktop, sandbox
from aevora_chat.config import Account, AppConfig, Theme, config_path
from aevora_chat.lock import Backoff, IdleTracker, check_secret, hash_secret, verify_secret
from aevora_chat.web_rules import (
    badge_text,
    chrome_user_agent,
    is_video,
    is_whatsapp_origin,
    opens_externally,
    parse_unread,
    stays_inside,
)

# ---- config ---------------------------------------------------------------------


def test_config_roundtrip_and_private_file() -> None:
    cfg = AppConfig(theme=Theme.DARK, accounts=[Account("Personal"), Account("Work", zoom=1.2)])
    cfg.lock.enabled = True
    cfg.lock.pin_hash = "scrypt$x"
    cfg.save()
    loaded = AppConfig.load()
    assert loaded == cfg
    assert loaded.theme is Theme.DARK
    assert stat.S_IMODE(config_path().stat().st_mode) == 0o600
    assert stat.S_IMODE(config_path().parent.stat().st_mode) == 0o700


def test_config_ignores_unknown_keys() -> None:
    cfg = AppConfig.from_dict(
        {"future": 1, "lock": {"new": 2}, "accounts": [{"name": "A", "x": 3}]}
    )
    assert cfg.accounts[0].name == "A"


def test_validation() -> None:
    cfg = AppConfig(accounts=[Account("A"), Account("a"), Account("B", zoom=4)])
    cfg.lock.enabled = True
    errors = cfg.validate()
    assert any("same name" in e for e in errors)
    assert any("Zoom" in e for e in errors)
    assert any("PIN" in e for e in errors)
    assert AppConfig(accounts=[Account("A")]).validate() == []


def test_initials_and_colours() -> None:
    assert Account("Dele Efunnuga").initials == "DE"
    assert Account("work").initials == "WO"
    cfg = AppConfig(accounts=[Account("A", colour="#25a35a")])
    assert cfg.next_colour() != "#25a35a"


# ---- lock -------------------------------------------------------------------------


def test_pin_hash_verifies_and_rejects() -> None:
    stored = hash_secret("2468")
    assert stored.startswith("scrypt$") and "2468" not in stored
    assert verify_secret("2468", stored)
    assert not verify_secret("2469", stored)
    assert not verify_secret("2468", "garbage")
    assert hash_secret("2468") != stored  # random salt


@pytest.mark.parametrize("bad", ["12", "1111", "1234", "password", "x" * 200])
def test_weak_secrets_refused(bad: str) -> None:
    assert check_secret(bad) is not None


def test_backoff_and_idle() -> None:
    now = [100.0]
    b = Backoff(clock=lambda: now[0])
    for _ in range(3):
        b.fail()
    assert b.wait_seconds() == 0
    b.fail()
    assert b.wait_seconds() == 2
    b.fail()
    assert b.wait_seconds() == 4
    b.reset()
    assert b.wait_seconds() == 0
    idle = IdleTracker(clock=lambda: now[0])
    now[0] += 599
    assert not idle.should_lock(10)
    now[0] += 2
    assert idle.should_lock(10)
    idle.touch()
    assert not idle.should_lock(10)


# ---- web rules ---------------------------------------------------------------------


def test_only_whatsapp_stays_inside() -> None:
    assert stays_inside("https://web.whatsapp.com/")
    assert stays_inside("blob:https://web.whatsapp.com/1234")
    assert not stays_inside("http://web.whatsapp.com/")
    assert not stays_inside("https://web.whatsapp.com.evil.example/")
    assert not stays_inside("https://www.bbc.co.uk/news")
    assert opens_externally("https://www.bbc.co.uk/news")
    assert not opens_externally("javascript:alert(1)")
    assert not opens_externally("file:///etc/passwd")
    assert is_whatsapp_origin("https://web.whatsapp.com")
    assert not is_whatsapp_origin("https://evil.example")


def test_unread_and_badges() -> None:
    assert parse_unread("(3) WhatsApp") == 3
    assert parse_unread("(120+) WhatsApp") == 120
    assert parse_unread("WhatsApp") == 0
    assert badge_text(0) == "" and badge_text(7) == "7" and badge_text(150) == "99+"


def test_user_agent_and_video() -> None:
    ua = chrome_user_agent("140.0.7339.264")
    assert "Chrome/140.0.0.0" in ua and "QtWebEngine" not in ua
    assert is_video("clip.MP4") and is_video("x", "video/webm") and not is_video("a.jpg")


# ---- desktop integration and sandbox ------------------------------------------------


def test_desktop_entry_and_autostart(monkeypatch: pytest.MonkeyPatch) -> None:
    assert desktop.ensure_desktop_entry() is False  # not an AppImage, nothing installed
    monkeypatch.setenv("APPIMAGE", "/home/d/Applications/Aevora Chat.AppImage")
    assert desktop.ensure_desktop_entry() is True
    text = desktop.desktop_file_path().read_text()
    assert 'Exec="/home/d/Applications/Aevora Chat.AppImage"' in text
    assert "Name=Aevora Chat" in text
    desktop.set_autostart(True)
    auto = desktop.autostart_path().read_text()
    assert 'Exec="/home/d/Applications/Aevora Chat.AppImage" --minimised' in auto
    desktop.set_autostart(False)
    assert not desktop.autostart_path().exists()


def test_userns_detection(tmp_path: Path) -> None:
    f = tmp_path / "proc/sys/kernel/apparmor_restrict_unprivileged_userns"
    f.parent.mkdir(parents=True)
    f.write_text("0\n")
    assert sandbox.userns_blocked(tmp_path) is False
    f.write_text("1\n")
    assert sandbox.userns_blocked(tmp_path) is True
