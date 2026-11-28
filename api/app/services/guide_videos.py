"""Interview tip videos in private Blob Storage (container guide-videos).

Admins upload straight from the browser through a short-lived link; the API
then checks the file is an MP4 that browsers can stream. Viewers get read-only
links: the preview image's link stays the same within an hour, so the browser
caches it; the video's link is created only when someone presses Play.
Videos are never sent to any AI.
"""
from __future__ import annotations

import struct
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from azure.core.exceptions import ResourceNotFoundError
from azure.storage.blob import BlobSasPermissions

from app.config import get_settings
from app.services import recordings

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


def _container() -> str:
    return get_settings().guide_videos_container


async def upload_link(name: str) -> str:
    """Create/write only, this one file."""
    expiry = datetime.now(timezone.utc) + timedelta(minutes=UPLOAD_MINUTES)
    return await recordings.signed_link(_container(), name, BlobSasPermissions(create=True, write=True), expiry)


async def play_link(name: str) -> str:
    """Read only, from now for PLAY_HOURS."""
    expiry = datetime.now(timezone.utc) + timedelta(hours=PLAY_HOURS)
    return await recordings.signed_link(_container(), name, BlobSasPermissions(read=True), expiry)


def _hour_window(now: datetime) -> tuple[datetime, datetime]:
    """Start and expiry fixed within the hour, so the link (and the browser's cache) stays the same."""
    hour = now.replace(minute=0, second=0, microsecond=0)
    return hour - timedelta(minutes=5), hour + timedelta(hours=2)


async def poster_link(name: str, now: datetime | None = None) -> str:
    start, expiry = _hour_window(now or datetime.now(timezone.utc))
    return await recordings.signed_link(_container(), name, BlobSasPermissions(read=True), expiry, start=start)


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
    async with recordings.client() as service:
        blob = service.get_blob_client(_container(), name)
        try:
            props = await blob.get_blob_properties()
        except ResourceNotFoundError as exc:
            raise VideoRejected("The upload did not arrive. Please try again.") from exc
        problem = None
        if props.size > MAX_VIDEO_BYTES:
            problem = "The video is larger than 500 MB."
        else:
            head = await (await blob.download_blob(offset=0, length=min(props.size, 64 * 1024))).readall()
            if not streamable_mp4(head, props.size):
                problem = f"This video cannot start playing before it is fully loaded. {EXPORT_HINT}"
        if problem:
            await blob.delete_blob(delete_snapshots="include")
            raise VideoRejected(problem)
    return StoredVideo(size=props.size)


async def verify_poster(name: str) -> None:
    async with recordings.client() as service:
        blob = service.get_blob_client(_container(), name)
        try:
            props = await blob.get_blob_properties()
        except ResourceNotFoundError as exc:
            raise VideoRejected("The preview image did not arrive. Please try again.") from exc
        content_type = (props.content_settings.content_type or "").split(";")[0].strip().lower()
        if props.size > MAX_POSTER_BYTES or content_type not in POSTER_TYPES:
            await blob.delete_blob(delete_snapshots="include")
            raise VideoRejected("The preview must be a JPEG or PNG image up to 2 MB.")


async def delete(name: str | None) -> None:
    if not name:
        return
    async with recordings.client() as service:
        try:
            await service.get_blob_client(_container(), name).delete_blob(delete_snapshots="include")
        except ResourceNotFoundError:
            pass
