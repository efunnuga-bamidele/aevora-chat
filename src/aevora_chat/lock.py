"""App lock: PIN/password hashing (scrypt) and idle tracking. Pure Python, unit-tested."""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import time
from collections.abc import Callable

# scrypt cost: ~50 ms on a laptop, slow enough to make guessing a stolen hash expensive.
_N, _R, _P = 2**15, 8, 1
_MAXMEM = 64 * 1024 * 1024
MIN_SECRET_LEN = 4
MAX_SECRET_LEN = 128


def check_secret(secret: str) -> str | None:
    """Returns a problem with the chosen PIN/password, or None if it is acceptable."""
    if len(secret) < MIN_SECRET_LEN:
        return f"Use at least {MIN_SECRET_LEN} characters or digits."
    if len(secret) > MAX_SECRET_LEN:
        return "That is too long."
    if secret.isdigit() and len(set(secret)) == 1:
        return "Choose a PIN that isn't the same digit repeated."
    if secret in {"1234", "12345", "123456", "0000", "password"}:
        return "That PIN is too easy to guess."
    return None


def hash_secret(secret: str, salt: bytes | None = None) -> str:
    salt = salt or os.urandom(16)
    digest = hashlib.scrypt(secret.encode(), salt=salt, n=_N, r=_R, p=_P, maxmem=_MAXMEM, dklen=32)
    enc = base64.b64encode
    return f"scrypt${_N}${_R}${_P}${enc(salt).decode()}${enc(digest).decode()}"


def verify_secret(secret: str, stored: str) -> bool:
    try:
        scheme, n, r, p, salt_b64, digest_b64 = stored.split("$")
        if scheme != "scrypt":
            return False
        salt = base64.b64decode(salt_b64)
        want = base64.b64decode(digest_b64)
        got = hashlib.scrypt(
            secret.encode(),
            salt=salt,
            n=int(n),
            r=int(r),
            p=int(p),
            maxmem=_MAXMEM,
            dklen=len(want),
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(got, want)


class Backoff:
    """Slows down repeated wrong guesses: 0 s for the first 3, then doubling up to 60 s."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self.clock = clock
        self.failures = 0
        self.locked_until = 0.0

    def wait_seconds(self) -> float:
        return max(0.0, self.locked_until - self.clock())

    def fail(self) -> None:
        self.failures += 1
        if self.failures > 3:
            self.locked_until = self.clock() + min(60.0, 2.0 ** (self.failures - 3))

    def reset(self) -> None:
        self.failures = 0
        self.locked_until = 0.0


class IdleTracker:
    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self.clock = clock
        self.last_activity = clock()

    def touch(self) -> None:
        self.last_activity = self.clock()

    def idle_for(self) -> float:
        return self.clock() - self.last_activity

    def should_lock(self, idle_minutes: int) -> bool:
        return self.idle_for() >= idle_minutes * 60
