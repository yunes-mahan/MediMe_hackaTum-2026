"""Add a patient: from text (typed or dictated), a file, or a published case found
on the web. The result is an unverified draft; an admin checks and publishes it.
"""
from __future__ import annotations

import logging
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from neo4j import AsyncSession
from openai import OpenAIError
from pydantic import BaseModel, Field, ValidationError

from app.services import ai_key
from app.auth import current_user
from app.graph.driver import get_neo4j_session
from app.graph.repositories import activity
from app.graph.repositories import patient_case as repo
from app.schemas.user import UserOut
from app.services import case_extract
from app.services.document_text import MAX_BYTES, UnsupportedDocument, extract_text
from app.services.openai_client import get_openai_client

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/case-drafts", tags=["add patient"])

Lang = Literal["de", "en"]
_KEY = r"^[a-z0-9-]{1,80}$"


class FromText(BaseModel):
    text: str = Field(..., min_length=40, max_length=case_extract.MAX_INPUT_CHARS)
    language: Lang = "de"
    specialty: str | None = Field(None, pattern=_KEY)
    task: str | None = Field(None, pattern=_KEY)


class FromWeb(BaseModel):
    topic: str = Field(..., min_length=3, max_length=300, description="e.g. 'Pneumonie bei älterer Patientin'")
    language: Lang = "de"
    specialty: str | None = Field(None, pattern=_KEY)
    task: str | None = Field(None, pattern=_KEY)


class DraftOut(BaseModel):
    id: str
    title: str
    source: Literal["admin", "web"]
    source_urls: list[str] = Field(default_factory=list)


def _require_key() -> None:
    if ai_key.missing():
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Adding patients needs the OpenAI API key: an admin adds it under Manage → AI key.")


async def _keys(session: AsyncSession) -> tuple[list[str], list[str]]:
    return [s.key for s in await repo.list_specialties(session)], [t.key for t in await repo.list_tasks(session)]


async def _save(
    session: AsyncSession, user: UserOut, material: str, body_lang: str, specialty: str | None, task: str | None,
    *, source: Literal["admin", "web"], urls: list[str] | None = None,
) -> DraftOut:
    specialties, tasks = await _keys(session)
    try:
        case = await case_extract.extract_case(
            get_openai_client(), material, language=body_lang, specialties=specialties, tasks=tasks,
            specialty_hint=specialty, task_hint=task,
        )
        await repo.upsert_case(session, case, force=True, status="draft", source=source, verified=False,
                               source_urls=urls, created_by=user.id)
    except (OpenAIError, ValidationError, ValueError, KeyError, TypeError) as exc:
        logger.exception("Could not build a case draft")
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Could not build a patient from this. Please try again.") from exc
    await activity.record(session, actor_id=user.id, action="case.draft", item_kind="case", item_id=case.id,
                          item_label=case.title)
    return DraftOut(id=case.id, title=case.title, source=source, source_urls=urls or [])


@router.post("/from-text", status_code=201, response_model=DraftOut)
async def from_text(
    body: FromText, session: AsyncSession = Depends(get_neo4j_session), user: UserOut = Depends(current_user)
) -> DraftOut:
    """From notes, typed or dictated."""
    _require_key()
    return await _save(session, user, body.text, body.language, body.specialty, body.task, source="admin")


@router.post("/from-file", status_code=201, response_model=DraftOut)
async def from_file(
    file: UploadFile = File(..., description="PDF, Word, PowerPoint or text, up to 10 MB"),
    language: Lang = Form("de"),
    specialty: str | None = Form(None, pattern=_KEY),
    task: str | None = Form(None, pattern=_KEY),
    session: AsyncSession = Depends(get_neo4j_session),
    user: UserOut = Depends(current_user),
) -> DraftOut:
    _require_key()
    data = await file.read(MAX_BYTES + 1)
    try:
        document = extract_text(file.filename or "", data)
    except UnsupportedDocument as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    return await _save(session, user, document.text, language, specialty, task, source="admin")


@router.post("/from-web", status_code=201, response_model=DraftOut)
async def from_web(
    body: FromWeb, session: AsyncSession = Depends(get_neo4j_session), user: UserOut = Depends(current_user)
) -> DraftOut:
    """Search published cases on the web and build an unverified draft from them."""
    _require_key()
    request = body.topic + (f" (specialty: {body.specialty})" if body.specialty else "") + (
        f" (communication task: {body.task})" if body.task else "")
    try:
        material, urls = await case_extract.research_material(get_openai_client(), request, language=body.language)
    except (OpenAIError, ValueError) as exc:
        logger.exception("Web research for a case failed")
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "The web search did not work. Please try again.") from exc
    return await _save(session, user, material, body.language, body.specialty, body.task, source="web", urls=urls)
