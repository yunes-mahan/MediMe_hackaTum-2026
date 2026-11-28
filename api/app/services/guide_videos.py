"""Tip videos in local file storage (area guide-videos).

Admins upload straight from the browser through a short-lived link; the API
then checks the file is an MP4 that browsers can stream. Viewers get read-only
links: the preview image's link stays the same within an hour, so the browser
caches it; the video's link is created only when someone presses Play.
Videos are never sent to any AI.
"""
from __future__ import annotations

import re
import struct
import uuid
from urllib.parse import parse_qs, urlparse
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from app.services import file_store

MAX_VIDEO_BYTES = 500 * 1024 * 1024
MAX_POSTER_BYTES = 2 * 1024 * 1024
UPLOAD_MINUTES = 60  # a large video on a slow connection
PLAY_HOURS = 2  # long enough to watch, short enough to not be worth sharing
POSTER_TYPES = ("image/jpeg", "image/png")
EXPORT_HINT = (
    "Export it as MP4 (H.264) with \"Web optimized\" or \"Fast start\" turned on, "
    "for example in HandBrake or QuickTime, and upload it again."
)


class VideoRejected(ValueError):
    """The uploaded file cannot be used; the message is safe to show to the admin."""


def video_blob(video_id: str) -> str:
    return f"{video_id}.mp4"


def poster_blob(video_id: str, ext: str) -> str:
    """A new name for every preview, so a replaced preview is never served from a cache."""
    return f"{video_id}-poster-{uuid.uuid4().hex[:8]}.{ext}"


AREA = "guide-videos"


async def upload_link(name: str) -> str:
    """Write only, this one file."""
    expiry = datetime.now(timezone.utc) + timedelta(minutes=UPLOAD_MINUTES)
    return file_store.signed_link(AREA, name, "w", expiry)


async def play_link(name: str) -> str:
    """Read only, from now for PLAY_HOURS."""
    expiry = datetime.now(timezone.utc) + timedelta(hours=PLAY_HOURS)
    return file_store.signed_link(AREA, name, "r", expiry)


def _hour_window(now: datetime) -> tuple[datetime, datetime]:
    """Start and expiry fixed within the hour, so the link (and the browser's cache) stays the same."""
    hour = now.replace(minute=0, second=0, microsecond=0)
    return hour - timedelta(minutes=5), hour + timedelta(hours=2)


async def poster_link(name: str, now: datetime | None = None) -> str:
    _start, expiry = _hour_window(now or datetime.now(timezone.utc))
    return file_store.signed_link(AREA, name, "r", expiry)


def streamable_mp4(head: bytes, size: int) -> bool:
    """True if the first bytes show an MP4 whose index (moov) comes before the media
    data (mdat), or a fragmented MP4: both start playing before they are fully loaded."""
    offset = 0
    first = True
    while offset + 8 <= len(head):
        box_size, box_type = struct.unpack(">I4s", head[offset : offset + 8])
        if box_size == 1 and offset + 16 <= len(head):
            box_size = struct.unpack(">Q", head[offset + 8 : offset + 16])[0]
        if first and box_type != b"ftyp":
            return False
        first = False
        if box_type in (b"moov", b"moof"):
            return True
        if box_type == b"mdat":
            return False
        if box_size < 8 or offset + box_size > size:
            return False
        offset += box_size
    return False


@dataclass
class StoredVideo:
    size: int


async def verify_video(name: str) -> StoredVideo:
    """The uploaded video if usable; otherwise it is deleted and rejected with a hint."""
    try:
        stored = await file_store.stat(AREA, name)
    except file_store.FileNotFound as exc:
        raise VideoRejected("The upload did not arrive. Please try again.") from exc
    problem = None
    if stored.size > MAX_VIDEO_BYTES:
        problem = "The video is larger than 500 MB."
    else:
        head = await file_store.read_head(AREA, name, min(stored.size, 64 * 1024))
        if not streamable_mp4(head, stored.size):
            problem = f"This video cannot start playing before it is fully loaded. {EXPORT_HINT}"
    if problem:
        await file_store.delete(AREA, name)
        raise VideoRejected(problem)
    return StoredVideo(size=stored.size)


async def verify_poster(name: str) -> None:
    try:
        stored = await file_store.stat(AREA, name)
    except file_store.FileNotFound as exc:
        raise VideoRejected("The preview image did not arrive. Please try again.") from exc
    if stored.size > MAX_POSTER_BYTES or stored.content_type not in POSTER_TYPES:
        await file_store.delete(AREA, name)
        raise VideoRejected("The preview must be a JPEG or PNG image up to 2 MB.")


async def delete(name: str | None) -> None:
    if not name:
        return
    try:
        await file_store.delete(AREA, name)
    except file_store.FileNotFound:
        pass


_YOUTUBE_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")


def youtube_id(url: str) -> str | None:
    """The 11-character video id from a YouTube link (watch, youtu.be, shorts, embed, live), or None."""
    try:
        parsed = urlparse(url.strip())
    except ValueError:
        return None
    host = (parsed.hostname or "").lower().removeprefix("www.").removeprefix("m.")
    candidate = None
    if host == "youtu.be":
        candidate = parsed.path.lstrip("/").split("/")[0]
    elif host in ("youtube.com", "youtube-nocookie.com", "music.youtube.com"):
        if parsed.path == "/watch":
            candidate = (parse_qs(parsed.query).get("v") or [None])[0]
        else:
            parts = parsed.path.strip("/").split("/")
            if len(parts) >= 2 and parts[0] in ("shorts", "embed", "live", "v"):
                candidate = parts[1]
    return candidate if candidate and _YOUTUBE_ID.match(candidate) else None


def youtube_poster(video_id: str) -> str:
    return f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"
