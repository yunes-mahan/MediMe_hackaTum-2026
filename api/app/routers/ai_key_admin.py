"""Admin → AI key: the OpenAI API key, set in the app instead of api/.env.

Only the last four characters are ever returned. A new key is tested with
OpenAI before it is saved. Needs the Maintenance permission.
"""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from neo4j import AsyncSession
from pydantic import BaseModel, Field

from app.auth import require
from app.graph.driver import get_neo4j_session
from app.graph.repositories import activity
from app.schemas.user import UserOut
from app.services import ai_key

router = APIRouter(prefix="/admin/ai-key", tags=["ai key"], dependencies=[Depends(require("maintenance"))])


class KeyStatusOut(BaseModel):
    source: Literal["manage", "env"] | None = Field(None, description="manage = set here; env = api/.env; null = none")
    hint: str | None = Field(None, description="First and last characters only, e.g. sk-…abcd")
    set_at: datetime | None = None
    set_by: str | None = None


class KeyIn(BaseModel):
    api_key: str = Field(..., min_length=20, max_length=300)


class TestOut(BaseModel):
    ok: bool
    message: str


def _status() -> KeyStatusOut:
    s = ai_key.status()
    return KeyStatusOut(source=s.source, hint=s.hint, set_at=s.set_at, set_by=s.set_by)


@router.get("", response_model=KeyStatusOut)
async def get_status() -> KeyStatusOut:
    return _status()


@router.put("", response_model=KeyStatusOut)
async def set_key(
    body: KeyIn,
    session: AsyncSession = Depends(get_neo4j_session),
    admin: UserOut = Depends(require("maintenance")),
) -> KeyStatusOut:
    """Tested with OpenAI first; saved only if it is accepted."""
    try:
        key = ai_key.check_format(body.api_key)
        await ai_key.verify(key)
    except ai_key.KeyRejected as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    ai_key.save(key, set_by=admin.name or admin.email or admin.id)
    # The log says that it changed, never the key.
    await activity.record(session, actor_id=admin.id, action="settings.ai_key", item_kind="settings",
                          item_id="openai", item_label=f"OpenAI key {ai_key.hint(key)}")
    return _status()


@router.post("/test", response_model=TestOut)
async def test_key() -> TestOut:
    key = ai_key.current_key()
    if key is None:
        return TestOut(ok=False, message="No key is set.")
    try:
        await ai_key.verify(key)
    except ai_key.KeyRejected as exc:
        return TestOut(ok=False, message=str(exc))
    return TestOut(ok=True, message="OpenAI accepts the key.")


@router.delete("", response_model=KeyStatusOut)
async def remove_key(
    session: AsyncSession = Depends(get_neo4j_session), admin: UserOut = Depends(require("maintenance"))
) -> KeyStatusOut:
    """Removes the key set here; the one in api/.env (if any) is used again."""
    if ai_key.remove():
        await activity.record(session, actor_id=admin.id, action="settings.ai_key_remove", item_kind="settings",
                              item_id="openai", item_label="OpenAI key")
    return _status()
