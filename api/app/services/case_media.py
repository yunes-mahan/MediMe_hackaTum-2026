"""Files of a case: scans of earlier records, examination images and sounds.

What a file is (kind, title, which record) lives in Neo4j as a CaseMedia node;
the bytes live in local file storage, area case-media, as
`<case id>/<media id>.<ext>`. The type is detected from the content, never
trusted from the upload. Read links stay the same within an hour, so browsers
cache them.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.services import file_store

AREA = "case-media"
MAX_IMAGE_BYTES = 8 * 1024 * 1024
MAX_SOUND_BYTES = 15 * 1024 * 1024
IMAGE_TYPES = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp"}
DOCUMENT_TYPES = {**IMAGE_TYPES, "application/pdf": "pdf"}
MAX_DOCUMENT_BYTES = 15 * 1024 * 1024
SOUND_TYPES = {"audio/mpeg": "mp3", "audio/wav": "wav", "audio/ogg": "ogg", "audio/mp4": "m4a", "audio/webm": "webm"}
SEED_MEDIA_DIR = Path(__file__).resolve().parents[1] / "graph" / "seed" / "media"


class MediaRejected(ValueError):
    """The file cannot be used; the message is safe to show."""


def sniff(data: bytes) -> str | None:
    """Content type from the first bytes, or None if it is not a supported image or sound."""
    head = data[:16]
    if head.startswith(b"%PDF-"):
        return "application/pdf"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if head.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image/webp"
    if head[:4] == b"RIFF" and head[8:12] == b"WAVE":
        return "audio/wav"
    if head.startswith(b"ID3") or (len(head) > 1 and head[0] == 0xFF and head[1] & 0xE0 == 0xE0):
        return "audio/mpeg"
    if head.startswith(b"OggS"):
        return "audio/ogg"
    if head[4:8] == b"ftyp":
        return "audio/mp4"
    if head.startswith(b"\x1a\x45\xdf\xa3"):
        return "audio/webm"
    return None


def check(data: bytes, *, sound: bool, document: bool = False) -> tuple[str, str]:
    """(content type, extension) of an upload, or MediaRejected. Documents (record scans) may also be PDFs."""
    content_type = sniff(data)
    allowed = SOUND_TYPES if sound else DOCUMENT_TYPES if document else IMAGE_TYPES
    if content_type not in allowed:
        raise MediaRejected(
            "This is not a supported sound (MP3, WAV, OGG, M4A, WebM)." if sound
            else "This is not a supported document (PDF, PNG, JPEG, WebP)." if document
            else "This is not a supported image (PNG, JPEG, WebP)."
        )
    limit = MAX_SOUND_BYTES if sound else MAX_DOCUMENT_BYTES if content_type == "application/pdf" else MAX_IMAGE_BYTES
    if len(data) > limit:
        raise MediaRejected(f"The file is larger than {limit // (1024 * 1024)} MB.")
    return content_type, allowed[content_type]


def new_id() -> str:
    return uuid.uuid4().hex


def file_name(case_id: str, media_id: str, ext: str) -> str:
    return f"{case_id}/{media_id}.{ext}"


async def store(name: str, data: bytes, content_type: str) -> None:
    await file_store.write(AREA, name, data, content_type)


async def delete(name: str | None) -> None:
    if name:
        await file_store.delete(AREA, name)


def read_link(name: str, now: datetime | None = None) -> str:
    """The same link within the hour (browser cache), valid at least an hour."""
    hour = (now or datetime.now(timezone.utc)).replace(minute=0, second=0, microsecond=0)
    return file_store.signed_link(AREA, name, "r", hour + timedelta(hours=2))


def seed_file(case_id: str, file: str) -> Path:
    return SEED_MEDIA_DIR / case_id / file


def sign_chart(chart):
    """Turn the scan file names in a chart's records into read links (in place); returns the chart."""
    for record in chart.records:
        if record.scan_url:
            record.scan_url = read_link(record.scan_url)
        for f in record.files:
            f.url = read_link(f.url)
    return chart
