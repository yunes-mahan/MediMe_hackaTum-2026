"""The OpenAI API key: set by an admin in Manage, or OPENAI_API_KEY in api/.env.

A key saved in Manage wins. It is stored encrypted (AES-GCM, key derived from
AUTH_SECRET) in a hidden folder of the files volume, which the file routes
never serve (only named areas are). The key is never logged, never stored in
Neo4j and never sent to the browser: the admin page only sees its last four
characters. The file is re-read when it changes, so a new key applies at once.
"""
from __future__ import annotations

import base64
import json
import os
import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

import httpx
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from app.config import OPENAI_KEY_PLACEHOLDER, get_settings

Source = Literal["manage", "env"]
_lock = threading.Lock()
_cache: dict = {"mtime": None, "key": None, "meta": None}


class KeyRejected(ValueError):
    """The key cannot be used; the message is safe to show."""


@dataclass
class KeyStatus:
    source: Source | None
    hint: str | None  # e.g. "sk-…abcd"
    set_at: datetime | None = None
    set_by: str | None = None


def _path() -> Path:
    return Path(get_settings().files_dir) / ".secrets" / "openai-key.json"


def _aes() -> AESGCM:
    key = HKDF(algorithm=hashes.SHA256(), length=32, salt=b"patient-prep", info=b"openai-api-key").derive(
        get_settings().auth_secret.encode()
    )
    return AESGCM(key)


def _load() -> tuple[str | None, dict | None]:
    """The stored key and its meta, re-read only when the file changed."""
    path = _path()
    try:
        mtime = path.stat().st_mtime
    except FileNotFoundError:
        _cache.update(mtime=None, key=None, meta=None)
        return None, None
    with _lock:
        if _cache["mtime"] != mtime:
            data = json.loads(path.read_text())
            raw = base64.b64decode(data["value"])
            try:
                key = _aes().decrypt(raw[:12], raw[12:], None).decode()
            except Exception:  # noqa: BLE001  (AUTH_SECRET changed: the stored key is unreadable)
                key = None
            _cache.update(mtime=mtime, key=key, meta=data.get("meta"))
    return _cache["key"], _cache["meta"]


def _env_key() -> str | None:
    key = get_settings().openai_api_key
    return key if key and key != OPENAI_KEY_PLACEHOLDER else None


def current_key() -> str | None:
    stored, _ = _load()
    return stored or _env_key()


def missing() -> bool:
    return current_key() is None


def hint(key: str) -> str:
    return f"{key[:3]}…{key[-4:]}" if len(key) > 10 else "…"


def status() -> KeyStatus:
    stored, meta = _load()
    if stored:
        return KeyStatus(
            source="manage", hint=hint(stored),
            set_at=datetime.fromisoformat(meta["set_at"]) if meta and meta.get("set_at") else None,
            set_by=(meta or {}).get("set_by"),
        )
    env = _env_key()
    return KeyStatus(source="env" if env else None, hint=hint(env) if env else None)


def check_format(key: str) -> str:
    key = key.strip()
    if not key.startswith("sk-") or len(key) < 20 or any(c.isspace() for c in key):
        raise KeyRejected("This does not look like an OpenAI API key (it starts with sk-).")
    return key


async def verify(key: str) -> None:
    """Ask OpenAI whether it accepts the key (lists the models; costs nothing)."""
    from app.services.openai_client import base_url, ipv4_client

    try:
        async with ipv4_client(15.0) as http:
            resp = await http.get(f"{base_url()}/models", headers={"Authorization": f"Bearer {key}"})
    except httpx.HTTPError as exc:
        raise KeyRejected("OpenAI could not be reached. Check the internet connection and try again.") from exc
    if resp.status_code in (401, 403):
        raise KeyRejected("OpenAI did not accept this key.")
    if resp.status_code >= 400:
        raise KeyRejected(f"OpenAI answered with an error ({resp.status_code}). Try again later.")


def save(key: str, *, set_by: str) -> None:
    path = _path()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    nonce = os.urandom(12)
    value = base64.b64encode(nonce + _aes().encrypt(nonce, key.encode(), None)).decode()
    meta = {"set_at": datetime.now(timezone.utc).isoformat(), "set_by": set_by}
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"value": value, "meta": meta}))
    os.chmod(tmp, 0o600)
    tmp.replace(path)
    _changed()


def remove() -> bool:
    try:
        _path().unlink()
    except FileNotFoundError:
        return False
    _changed()
    return True


def _changed() -> None:
    with _lock:
        _cache.update(mtime=None, key=None, meta=None)
    from app.services.openai_client import get_openai_client

    get_openai_client.cache_clear()
