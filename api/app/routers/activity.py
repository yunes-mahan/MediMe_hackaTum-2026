"""Admin → Activity: who did what in the admin area (Manage accounts only)."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Query
from neo4j import AsyncSession
from pydantic import BaseModel, Field

from app.auth import require
from app.graph.driver import get_neo4j_session
from app.graph.repositories import activity as repo

router = APIRouter(prefix="/admin/activity", tags=["activity"], dependencies=[Depends(require("accounts.manage"))])

REMOVED = "removed account"


class ActivityEntryOut(BaseModel):
    id: str
    at: datetime
    actor_id: str
    actor_name: str = Field(..., description='"removed account" when the person no longer has one')
    action: str = Field(..., description="e.g. question.edit, video.remove, account.permissions")
    item_kind: str
    item_id: str
    item_label: str | None = None
    company: str | None = None
    changes: dict[str, Any] | None = Field(None, description="For edits: field -> [old, new]")


class ActivityPage(BaseModel):
    items: list[ActivityEntryOut]
    total: int
    page: int
    page_size: int


@router.get("", response_model=ActivityPage)
async def list_activity(
    actor_id: str | None = Query(None, max_length=100),
    company: str | None = Query(None, max_length=100),
    action: str | None = Query(None, max_length=40, description="Prefix, e.g. 'video' or 'question.delete'"),
    page: int = Query(1, ge=1),
    session: AsyncSession = Depends(get_neo4j_session),
) -> ActivityPage:
    rows, total = await repo.list_entries(
        session, actor_id=actor_id, company=company, action_prefix=action, page=page
    )
    return ActivityPage(
        items=[ActivityEntryOut(**{**r, "actor_name": r["actor_name"] or REMOVED}) for r in rows],
        total=total, page=page, page_size=repo.PAGE_SIZE,
    )
