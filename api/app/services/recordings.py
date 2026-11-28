"""Interview recordings in private Blob Storage (opt-in, owner-only).

Blob names are `<user id>/<session id>` (the format is stored as the blob's
content type), so a recording can only belong to the interview and person it
was created for.
"""
from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from azure.core.exceptions import ResourceNotFoundError
from azure.identity.aio import DefaultAzureCredential
from azure.storage.blob import BlobSasPermissions, UserDelegationKey, generate_blob_sas
from azure.storage.blob.aio import BlobServiceClient

from app.config import get_settings

logger = logging.getLogger(__name__)

MAX_BYTES = 500 * 1024 * 1024
LINK_MINUTES = 15
# What the call recorder produces: MP4 where the browser can record it (current
# Chrome/Edge), WebM otherwise (Firefox).
ALLOWED_TYPES = ("video/mp4", "video/webm", "audio/mp4", "audio/webm")


class RecordingRejected(ValueError):
    """The uploaded file is missing, too large or not a recording; the message is safe to show."""

_credential: DefaultAzureCredential | None = None


def client() -> BlobServiceClient:
    global _credential
    settings = get_settings()
    if not settings.assets_blob_endpoint:
        raise RuntimeError("ASSETS_BLOB_ENDPOINT is not configured")
    _credential = _credential or DefaultAzureCredential()
    return BlobServiceClient(settings.assets_blob_endpoint, credential=_credential)


def blob_name(user_id: str, session_id: str) -> str:
    return f"{user_id}/{session_id}"


# The delegation key signs the short-lived links (no account keys). Valid for a day,
# renewed an hour before it expires.
_key: UserDelegationKey | None = None
_key_expires: datetime | None = None
_key_lock = asyncio.Lock()


async def _delegation_key() -> UserDelegationKey:
    global _key, _key_expires
    now = datetime.now(timezone.utc)
    if _key is None or _key_expires is None or _key_expires - now < timedelta(hours=1):
        async with _key_lock:
            if _key is None or _key_expires is None or _key_expires - now < timedelta(hours=1):
                expires = now + timedelta(days=1)
                async with client() as service:
                    _key = await service.get_user_delegation_key(now - timedelta(minutes=5), expires)
                _key_expires = expires
    return _key


async def signed_link(
    container: str,
    name: str,
    permission: BlobSasPermissions,
    expiry: datetime,
    start: datetime | None = None,
) -> str:
    """A link for one file of the assets account, signed with the user delegation key."""
    settings = get_settings()
    account = settings.assets_blob_endpoint.split("//", 1)[1].split(".", 1)[0]
    sas = generate_blob_sas(
        account_name=account,
        container_name=container,
        blob_name=name,
        user_delegation_key=await _delegation_key(),
        permission=permission,
        start=start or datetime.now(timezone.utc) - timedelta(minutes=5),  # small clock differences
        expiry=expiry,
        protocol="https",
    )
    return f"{settings.assets_blob_endpoint.rstrip('/')}/{container}/{name}?{sas}"


async def _link(name: str, permission: BlobSasPermissions) -> str:
    expiry = datetime.now(timezone.utc) + timedelta(minutes=LINK_MINUTES)
    return await signed_link(get_settings().recordings_container, name, permission, expiry)


async def upload_link(name: str) -> str:
    """Create/write only, this one file, 15 minutes."""
    return await _link(name, BlobSasPermissions(create=True, write=True))


async def view_link(name: str) -> str:
    """Read only, this one file, 15 minutes."""
    return await _link(name, BlobSasPermissions(read=True))


@dataclass
class StoredRecording:
    size: int
    content_type: str


async def verify(name: str) -> StoredRecording:
    """The uploaded file, if it is a recording within the limit; otherwise deleted and rejected."""
    async with client() as service:
        blob = service.get_blob_client(get_settings().recordings_container, name)
        try:
            props = await blob.get_blob_properties()
        except ResourceNotFoundError as exc:
            raise RecordingRejected("The upload did not arrive. Please try again.") from exc
        content_type = (props.content_settings.content_type or "").split(";")[0].strip().lower()
        problem = None
        if props.size > MAX_BYTES:
            problem = "The recording is larger than 500 MB."
        elif content_type not in ALLOWED_TYPES:
            problem = "This file is not a supported recording."
        if problem:
            await blob.delete_blob(delete_snapshots="include")
            raise RecordingRejected(problem)
    return StoredRecording(size=props.size, content_type=content_type)


async def list_recordings() -> list[tuple[str, datetime]]:
    """(name, last modified) of every stored recording, for the cleanup."""
    async with client() as service:
        container = service.get_container_client(get_settings().recordings_container)
        return [(b.name, b.last_modified) async for b in container.list_blobs()]


async def delete_recording(name: str) -> None:
    """Delete a recording (and its snapshots); missing is fine. Soft delete keeps it 7 days."""
    async with client() as service:
        try:
            await service.get_blob_client(get_settings().recordings_container, name).delete_blob(
                delete_snapshots="include"
            )
        except ResourceNotFoundError:
            pass


async def close() -> None:
    global _credential, _key, _key_expires
    _key = _key_expires = None
    if _credential is not None:
        await _credential.close()
        _credential = None
