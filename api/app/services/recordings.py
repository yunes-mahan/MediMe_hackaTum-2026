"""Call recordings in local file storage (area recordings; opt-in, owner and tutor only).

The browser records the call itself. Only when the student clicks "Save" is the
file uploaded through a short-lived write link for exactly
`<user id>/<session id>`; the API then checks it and attaches it to the
conversation. A recording is deleted with its conversation.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from app.services import file_store

AREA = "recordings"
MAX_BYTES = file_store.MAX_UPLOAD_BYTES[AREA]
LINK_MINUTES = 30
# What the browser recorder produces: MP4 where it can (Chrome, Edge, Safari), WebM otherwise (Firefox).
ALLOWED_TYPES = ("video/mp4", "video/webm", "audio/mp4", "audio/webm")


class RecordingRejected(ValueError):
    """The uploaded file is missing, too large or not a recording; the message is safe to show."""


@dataclass
class StoredRecording:
    size: int
    content_type: str


def name_for(user_id: str, session_id: str) -> str:
    return f"{user_id}/{session_id}"


def _expiry() -> datetime:
    return datetime.now(timezone.utc) + timedelta(minutes=LINK_MINUTES)


def upload_link(name: str) -> str:
    return file_store.signed_link(AREA, name, "w", _expiry())


def view_link(name: str) -> str:
    return file_store.signed_link(AREA, name, "r", _expiry())


def base_type(content_type: str) -> str:
    return content_type.split(";")[0].strip().lower()


async def verify(name: str) -> StoredRecording:
    """The uploaded file if it is a recording within the limit; otherwise it is deleted and rejected."""
    try:
        stored = await file_store.stat(AREA, name)
    except file_store.FileNotFound as exc:
        raise RecordingRejected("The upload did not arrive. Please try again.") from exc
    content_type = base_type(stored.content_type)
    problem = None
    if stored.size > MAX_BYTES:
        problem = "The recording is larger than 500 MB."
    elif content_type not in ALLOWED_TYPES:
        problem = "This file is not a supported recording."
    if problem:
        await file_store.delete(AREA, name)
        raise RecordingRejected(problem)
    return StoredRecording(size=stored.size, content_type=content_type)


async def delete(name: str | None) -> None:
    if name:
        await file_store.delete(AREA, name)


async def list_all() -> list[tuple[str, datetime]]:
    return await file_store.list_files(AREA)
