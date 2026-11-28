"""Local file storage for tip videos, call recordings and case media (scans, examination images and sounds).

Files live under FILES_DIR/<area>/<name>, with the content type in a small
`<name>.meta` file next to each one. The browser never gets a path: it uploads
and plays through links this API signs (HMAC-SHA256 with FILE_LINK_SECRET) for
one file, one direction (read or write) and a limited time, like the Blob
Storage links before.
"""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import os
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal
from urllib.parse import quote, urlencode

from app.config import get_settings

Area = Literal["guide-videos", "recordings", "case-media"]
Mode = Literal["r", "w"]

# Names this app generates. Anything else is refused, so a name can never reach
# another file (no "..", no absolute paths).
_UUID = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
NAME_PATTERNS: dict[str, re.Pattern[str]] = {
    # <case id>/<media id>.<ext>
    "case-media": re.compile(r"^[a-z0-9-]{1,80}/[a-z0-9-]{1,80}\.(png|jpg|webp|pdf|mp3|wav|ogg|m4a|webm)$"),
    # <user id>/<session id>
    "recordings": re.compile(r"^[A-Za-z0-9_-]{1,64}/" + _UUID + r"$"),
    # <video id>.mp4 or <video id>-poster-<8 hex>.<jpg|png>
    "guide-videos": re.compile(r"^" + _UUID + r"(\.mp4|-poster-[0-9a-f]{8}\.(jpg|png))$"),
}
# Largest file a write link accepts.
MAX_UPLOAD_BYTES: dict[str, int] = {
    "guide-videos": 500 * 1024 * 1024,
    "recordings": 500 * 1024 * 1024,
    "case-media": 15 * 1024 * 1024,
}
META_SUFFIX = ".meta"


class FileNotFound(LookupError):
    """No such file (or a name this app would never create)."""


class TooLarge(ValueError):
    """The upload is larger than its area allows."""


@dataclass
class StoredFile:
    size: int
    content_type: str
    modified: datetime


def _root() -> Path:
    return Path(get_settings().files_dir).resolve()


def valid_name(area: str, name: str) -> bool:
    pattern = NAME_PATTERNS.get(area)
    return bool(pattern and pattern.match(name))


def path(area: str, name: str) -> Path:
    """The file's location; FileNotFound for an unknown area or a name we never create."""
    if not valid_name(area, name):
        raise FileNotFound(f"{area}/{name}")
    root = _root()
    target = (root / area / name).resolve()
    if root not in target.parents:  # belt and braces on top of the pattern
        raise FileNotFound(f"{area}/{name}")
    return target


def _meta(target: Path) -> Path:
    return target.with_name(target.name + META_SUFFIX)


# ---------- Reading and writing (blocking work runs in a thread) ----------


def _write(target: Path, data: bytes, content_type: str) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(f".{target.name}.part")
    tmp.write_bytes(data)
    _meta(target).write_text(content_type)
    os.replace(tmp, target)


async def write(area: str, name: str, data: bytes, content_type: str) -> None:
    await asyncio.to_thread(_write, path(area, name), data, content_type)


async def read(area: str, name: str) -> tuple[bytes, str]:
    target = path(area, name)
    try:
        data = await asyncio.to_thread(target.read_bytes)
    except FileNotFoundError as exc:
        raise FileNotFound(f"{area}/{name}") from exc
    return data, _content_type(target)


async def read_head(area: str, name: str, length: int) -> bytes:
    def head() -> bytes:
        with path(area, name).open("rb") as f:
            return f.read(length)

    try:
        return await asyncio.to_thread(head)
    except FileNotFoundError as exc:
        raise FileNotFound(f"{area}/{name}") from exc


def _content_type(target: Path) -> str:
    try:
        return _meta(target).read_text().strip() or "application/octet-stream"
    except FileNotFoundError:
        return "application/octet-stream"


def stat_path(target: Path) -> StoredFile:
    info = target.stat()
    return StoredFile(
        size=info.st_size,
        content_type=_content_type(target),
        modified=datetime.fromtimestamp(info.st_mtime, tz=timezone.utc),
    )


async def stat(area: str, name: str) -> StoredFile:
    try:
        return await asyncio.to_thread(stat_path, path(area, name))
    except FileNotFoundError as exc:
        raise FileNotFound(f"{area}/{name}") from exc


async def delete(area: str, name: str) -> None:
    """Delete a file and its meta; missing is fine."""
    target = path(area, name)

    def remove() -> None:
        target.unlink(missing_ok=True)
        _meta(target).unlink(missing_ok=True)

    await asyncio.to_thread(remove)


async def list_files(area: str) -> list[tuple[str, datetime]]:
    """(name, last modified) of every file in an area."""
    base = _root() / area

    def walk() -> list[tuple[str, datetime]]:
        if not base.exists():
            return []
        found = []
        for p in base.rglob("*"):
            name = p.relative_to(base).as_posix()
            if p.is_file() and valid_name(area, name):
                found.append((name, datetime.fromtimestamp(p.stat().st_mtime, tz=timezone.utc)))
        return found

    return await asyncio.to_thread(walk)


def upload_part(target: Path) -> Path:
    """Where an upload is written until it is complete (never served)."""
    target.parent.mkdir(parents=True, exist_ok=True)
    return target.with_name(f".{target.name}.part")


def finish_upload(part: Path, target: Path, content_type: str) -> None:
    _meta(target).write_text(content_type)
    os.replace(part, target)


def discard(part: Path) -> None:
    part.unlink(missing_ok=True)


# ---------- Signed links ----------


def _signature(area: str, name: str, mode: str, expires: int) -> str:
    key = get_settings().file_link_secret.encode()
    message = f"{area}\n{name}\n{mode}\n{expires}".encode()
    return hmac.new(key, message, hashlib.sha256).hexdigest()


def signed_link(area: Area, name: str, mode: Mode, expiry: datetime) -> str:
    """A link to read or write this one file until `expiry`."""
    path(area, name)  # refuse names we never create
    expires = int(expiry.timestamp())
    query = urlencode({"mode": mode, "exp": expires, "sig": _signature(area, name, mode, expires)})
    base = get_settings().api_public_url.rstrip("/")
    return f"{base}/files/{area}/{quote(name)}?{query}"


def link_valid(area: str, name: str, mode: str, expires: int, signature: str, now: datetime | None = None) -> bool:
    if mode not in ("r", "w") or not valid_name(area, name):
        return False
    if expires < int((now or datetime.now(timezone.utc)).timestamp()):
        return False
    return hmac.compare_digest(_signature(area, name, mode, expires), signature)
