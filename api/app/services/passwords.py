"""Password hashing and session tokens for local accounts.

Passwords: scrypt (memory-hard, standard library), stored as
`scrypt$n$r$p$salt$hash`. Session: a JWT signed with AUTH_SECRET, carried in an
httpOnly cookie. It holds the account id and its password version, so changing
or resetting a password ends every other sign-in.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import string
import time
from collections import defaultdict, deque

import jwt

from app.config import get_settings

COOKIE_NAME = "pp_session"
SESSION_SECONDS = 14 * 24 * 3600
MIN_PASSWORD_LENGTH = 10

_N, _R, _P = 2**14, 8, 1
_ALGORITHM = "HS256"


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode()


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=_N, r=_R, p=_P, dklen=32)
    return f"scrypt${_N}${_R}${_P}${_b64(salt)}${_b64(digest)}"


def verify_password(password: str, stored: str | None) -> bool:
    """True if the password matches. Unknown formats and missing hashes never match."""
    if not stored:
        # Same work as a real check, so timing does not reveal unknown emails.
        hashlib.scrypt(password.encode(), salt=b"0" * 16, n=_N, r=_R, p=_P, dklen=32)
        return False
    try:
        scheme, n, r, p, salt, digest = stored.split("$")
        if scheme != "scrypt":
            return False
        actual = hashlib.scrypt(
            password.encode(), salt=base64.b64decode(salt), n=int(n), r=int(r), p=int(p), dklen=32
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(actual, base64.b64decode(digest))


def one_time_password() -> str:
    """12 characters an admin can read out or copy; the person changes it after signing in."""
    alphabet = "".join(c for c in string.ascii_letters + string.digits if c not in "0OolI1")
    return "".join(secrets.choice(alphabet) for _ in range(12))


def session_token(user_id: str, password_version: int, now: float | None = None) -> str:
    issued = int(now if now is not None else time.time())
    claims = {"sub": user_id, "pwv": password_version, "iat": issued, "exp": issued + SESSION_SECONDS}
    return jwt.encode(claims, get_settings().auth_secret, algorithm=_ALGORITHM)


def read_session(token: str) -> tuple[str, int] | None:
    """(user id, password version) of a valid, unexpired token; otherwise None."""
    try:
        claims = jwt.decode(
            token, get_settings().auth_secret, algorithms=[_ALGORITHM], options={"require": ["sub", "exp", "iat"]}
        )
    except jwt.PyJWTError:
        return None
    return str(claims["sub"]), int(claims.get("pwv", 0))


class LoginThrottle:
    """At most MAX_FAILURES failed sign-ins per email within WINDOW seconds (one API process)."""

    MAX_FAILURES = 5
    WINDOW = 15 * 60

    def __init__(self) -> None:
        self._failures: dict[str, deque[float]] = defaultdict(deque)

    def _recent(self, email: str, now: float) -> deque[float]:
        times = self._failures[email]
        while times and now - times[0] > self.WINDOW:
            times.popleft()
        return times

    def blocked(self, email: str, now: float | None = None) -> bool:
        return len(self._recent(email, now or time.time())) >= self.MAX_FAILURES

    def failed(self, email: str, now: float | None = None) -> None:
        now = now or time.time()
        self._recent(email, now).append(now)

    def succeeded(self, email: str) -> None:
        self._failures.pop(email, None)


login_throttle = LoginThrottle()
