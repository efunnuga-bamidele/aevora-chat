"""Pure rules for the web view: which URLs stay inside, unread counts, browser identity."""

from __future__ import annotations

import re
from urllib.parse import urlsplit

WHATSAPP_URL = "https://web.whatsapp.com/"
_INSIDE_HOSTS = {"web.whatsapp.com"}
_UNREAD_RE = re.compile(r"^\((\d+)\+?\)")
VIDEO_SUFFIXES = (".mp4", ".mov", ".m4v", ".webm", ".3gp", ".mkv", ".avi")


def stays_inside(url: str) -> bool:
    """Only WhatsApp Web itself (and in-page blob/data URLs) open inside the app."""
    parts = urlsplit(url)
    if parts.scheme in ("blob", "data", "about"):
        return True
    return parts.scheme == "https" and (parts.hostname or "") in _INSIDE_HOSTS


def opens_externally(url: str) -> bool:
    return urlsplit(url).scheme in ("http", "https", "mailto", "tel") and not stays_inside(url)


def is_whatsapp_origin(url: str) -> bool:
    parts = urlsplit(url)
    return parts.scheme == "https" and (parts.hostname or "") in _INSIDE_HOSTS


def parse_unread(title: str) -> int:
    """WhatsApp Web shows unread chats in the title, e.g. "(3) WhatsApp"."""
    m = _UNREAD_RE.match(title.strip())
    return int(m.group(1)) if m else 0


def chrome_user_agent(chromium_version: str) -> str:
    """WhatsApp Web only supports mainstream browsers; present as the matching Chrome."""
    major = chromium_version.split(".", 1)[0] or "140"
    return (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
        f"Chrome/{major}.0.0.0 Safari/537.36"
    )


def is_video(filename: str, mime: str = "") -> bool:
    return mime.startswith("video/") or filename.lower().endswith(VIDEO_SUFFIXES)


def badge_text(count: int) -> str:
    return "" if count <= 0 else ("99+" if count > 99 else str(count))
