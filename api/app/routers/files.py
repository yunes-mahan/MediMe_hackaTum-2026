"""Files behind signed links (file_store.signed_link).

No sign-in dependency on purpose: the link's signature is the permission, as
with the Blob Storage links before. A link is for one file, one direction
(read or write) and a limited time.
"""
from __future__ import annotations

import asyncio

from fastapi import APIRouter, HTTPException, Query, Request, status
from fastapi.responses import FileResponse

from app.services import file_store

router = APIRouter(prefix="/files", tags=["files"])


def _check(area: str, name: str, mode: str, exp: int, sig: str) -> None:
    if not file_store.link_valid(area, name, mode, exp, sig):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "This link is invalid or has expired")


@router.get("/{area}/{name:path}")
async def read_file(
    area: str,
    name: str,
    mode: str = Query(..., max_length=1),
    exp: int = Query(...),
    sig: str = Query(..., max_length=64),
) -> FileResponse:
    """The file, with byte ranges for video seeking."""
    _check(area, name, "r" if mode == "r" else "", exp, sig)
    target = file_store.path(area, name)
    try:
        stored = await asyncio.to_thread(file_store.stat_path, target)
    except FileNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "File not found") from exc
    return FileResponse(
        target,
        media_type=stored.content_type,
        headers={"Cache-Control": "private, max-age=3600", "X-Content-Type-Options": "nosniff"},
    )


@router.put("/{area}/{name:path}", status_code=201)
async def write_file(
    area: str,
    name: str,
    request: Request,
    mode: str = Query(..., max_length=1),
    exp: int = Query(...),
    sig: str = Query(..., max_length=64),
) -> None:
    """Store the request body as this file; the API checks it afterwards (complete endpoints)."""
    _check(area, name, "w" if mode == "w" else "", exp, sig)
    limit = file_store.MAX_UPLOAD_BYTES[area]
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > limit:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "The file is too large")
    target = file_store.path(area, name)
    part = await asyncio.to_thread(file_store.upload_part, target)
    size = 0
    try:
        with part.open("wb") as out:
            async for chunk in request.stream():
                size += len(chunk)
                if size > limit:
                    raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "The file is too large")
                await asyncio.to_thread(out.write, chunk)
        content_type = request.headers.get("content-type", "application/octet-stream").split(";")[0].strip().lower()
        await asyncio.to_thread(file_store.finish_upload, part, target, content_type)
    finally:
        await asyncio.to_thread(file_store.discard, part)
