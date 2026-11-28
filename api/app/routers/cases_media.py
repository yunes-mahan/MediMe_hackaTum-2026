"""Admin: files of a patient case. Scans of earlier records, examination images and sounds.

Upload, replace, rename or delete. What a file is lives in Neo4j (CaseMedia),
the bytes in local file storage. Uploads go through the API (at most 15 MB)
and their type is detected from the content.
"""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from neo4j import AsyncSession
from pydantic import BaseModel, Field

from app.auth import current_user, require
from app.graph.driver import get_neo4j_session
from app.graph.repositories import activity
from app.graph.repositories import patient_case as repo
from app.schemas.patient_case import CaseMediaOut, MediaKind
from app.schemas.user import UserOut
from app.services import case_media

router = APIRouter(prefix="/admin/cases", tags=["cases admin"], dependencies=[Depends(require("knowledge.edit"))])

_KEY = r"^[a-z0-9]+(-[a-z0-9]+)*$"


class MediaPatch(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=150)
    description: str | None = Field(None, max_length=1000)
    record_id: str | None = Field(None, pattern=_KEY)
    trigger: str | None = Field(None, max_length=300)


def _signed(media: CaseMediaOut) -> CaseMediaOut:
    return media.model_copy(update={"url": case_media.read_link(media.url)})


def _not_found(what: str = "File") -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, f"{what} not found")


async def _read(file: UploadFile, kind: MediaKind) -> tuple[bytes, str, str]:
    data = await file.read(case_media.MAX_SOUND_BYTES + 1)
    try:
        content_type, ext = case_media.check(data, sound=kind == "finding_sound", document=kind == "scan")
    except case_media.MediaRejected as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    return data, content_type, ext


@router.get("/{case_id}/media", response_model=list[CaseMediaOut])
async def list_media(case_id: str, session: AsyncSession = Depends(get_neo4j_session)) -> list[CaseMediaOut]:
    return [_signed(m) for m in await repo.list_media(session, case_id)]


@router.post("/{case_id}/media", status_code=201, response_model=CaseMediaOut)
async def add_media(
    case_id: str,
    file: UploadFile = File(..., description="Image (PNG, JPEG, WebP, up to 8 MB) or sound (up to 15 MB)"),
    kind: Literal["scan", "finding_image", "finding_sound"] = Form(...),
    title: str = Form(..., min_length=1, max_length=150),
    description: str | None = Form(None, max_length=1000),
    record_id: str | None = Form(None, pattern=_KEY),
    trigger: str | None = Form(None, max_length=300, description="Examination media: when the patient shows it"),
    session: AsyncSession = Depends(get_neo4j_session),
    admin: UserOut = Depends(current_user),
) -> CaseMediaOut:
    if kind == "scan" and not record_id:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "A scan belongs to a record: choose one.")
    if kind != "scan" and not (trigger or "").strip():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                            "Say when the patient shows it, e.g. 'the doctor asks to see the tongue'.")
    data, content_type, ext = await _read(file, kind)
    media_id = case_media.new_id()
    name = case_media.file_name(case_id, media_id, ext)
    await case_media.store(name, data, content_type)
    created = await repo.add_media(session, case_id, {
        "id": media_id, "kind": kind, "title": title.strip(), "description": (description or "").strip() or None,
        "record_key": record_id if kind == "scan" else None,
        "trigger": ((trigger or "").strip() or None) if kind != "scan" else None, "file": name, "content_type": content_type,
        "size": len(data),
    })
    if created is None:
        await case_media.delete(name)
        raise _not_found("Case")
    await activity.record(session, actor_id=admin.id, action="case.media_add", item_kind="case", item_id=case_id,
                          item_label=f"{case_id}: {title}")
    return _signed(created)


@router.patch("/{case_id}/media/{media_id}", response_model=CaseMediaOut)
async def edit_media(
    case_id: str, media_id: str, body: MediaPatch,
    session: AsyncSession = Depends(get_neo4j_session), admin: UserOut = Depends(current_user),
) -> CaseMediaOut:
    changes = body.model_dump(exclude_unset=True)
    if "record_id" in changes:
        changes["record_key"] = changes.pop("record_id")
    updated = await repo.update_media(session, case_id, media_id, changes)
    if updated is None:
        raise _not_found()
    await activity.record(session, actor_id=admin.id, action="case.media_edit", item_kind="case", item_id=case_id,
                          item_label=f"{case_id}: {updated[0].title}")
    return _signed(updated[0])


@router.put("/{case_id}/media/{media_id}/file", response_model=CaseMediaOut)
async def replace_file(
    case_id: str, media_id: str, file: UploadFile = File(...),
    session: AsyncSession = Depends(get_neo4j_session), admin: UserOut = Depends(current_user),
) -> CaseMediaOut:
    """A new file under a new name (so no browser shows the old one from its cache)."""
    current = await repo.get_media(session, case_id, media_id)
    if current is None:
        raise _not_found()
    data, content_type, ext = await _read(file, current.kind)
    name = case_media.file_name(case_id, case_media.new_id(), ext)
    await case_media.store(name, data, content_type)
    updated = await repo.update_media(
        session, case_id, media_id, {"file": name, "content_type": content_type, "size": len(data), "source": "admin"}
    )
    if updated is None:
        await case_media.delete(name)
        raise _not_found()
    await case_media.delete(updated[1])
    await activity.record(session, actor_id=admin.id, action="case.media_replace", item_kind="case",
                          item_id=case_id, item_label=f"{case_id}: {updated[0].title}")
    return _signed(updated[0])


@router.delete("/{case_id}/media/{media_id}", status_code=204)
async def delete_media(
    case_id: str, media_id: str,
    session: AsyncSession = Depends(get_neo4j_session), admin: UserOut = Depends(current_user),
) -> None:
    current = await repo.get_media(session, case_id, media_id)
    name = await repo.delete_media(session, case_id, media_id)
    if name is None or current is None:
        raise _not_found()
    await case_media.delete(name)
    await activity.record(session, actor_id=admin.id, action="case.media_remove", item_kind="case", item_id=case_id,
                          item_label=f"{case_id}: {current.title}")
