"""Progress (weak spots) across the signed-in person's kept live interviews."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from neo4j import AsyncSession

from app.auth import current_user
from app.graph.driver import get_neo4j_session
from app.graph.repositories import progress as repo
from app.schemas.progress import ProgressOut
from app.schemas.user import UserOut
from app.services import progress as service

router = APIRouter(prefix="/progress", tags=["progress"])


@router.get("", response_model=ProgressOut)
async def get_progress(
    session: AsyncSession = Depends(get_neo4j_session), user: UserOut = Depends(current_user)
) -> ProgressOut:
    return service.compute(await repo.reported_interviews(session, user.id))
