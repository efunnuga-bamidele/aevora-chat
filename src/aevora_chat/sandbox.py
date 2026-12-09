"""Chromium's sandbox needs unprivileged user namespaces. Some distributions block them
(e.g. Ubuntu 24.04+ via AppArmor), and the web engine then refuses to start."""

from __future__ import annotations

import os
from pathlib import Path

_CHECKS = (
    # (file, value that means "blocked")
    ("/proc/sys/kernel/apparmor_restrict_unprivileged_userns", "1"),
    ("/proc/sys/kernel/unprivileged_userns_clone", "0"),
    ("/proc/sys/user/max_user_namespaces", "0"),
)


def userns_blocked(root: Path = Path("/")) -> bool:
    for name, blocked in _CHECKS:
        try:
            value = (root / name.lstrip("/")).read_text().strip()
        except OSError:
            continue
        if value == blocked:
            return True
    return False


def running_as_root() -> bool:
    return hasattr(os, "geteuid") and os.geteuid() == 0


def disable_sandbox_env() -> None:
    os.environ["QTWEBENGINE_DISABLE_SANDBOX"] = "1"
