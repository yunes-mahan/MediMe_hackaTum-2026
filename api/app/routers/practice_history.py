"""The student's own practice answers with their feedback (History)."""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from neo4j import AsyncSession
from pydantic import BaseModel

from app.auth import current_user
from app.graph.driver import get_neo4j_session
from app.graph.repositories import practice_attempt as repo
from app.schemas.user import UserOut
from app.services.scenario_feedback import ScenarioFeedback

router = APIRouter(prefix="/practice-attempts", tags=["history"])


class PracticeAttemptOut(BaseModel):
    id: str
    case_id: str
    case_title: str | None = None
    patient_name: str | None = None
    situation: str | None = None
    patient_says: str | None = None
    answer: str
    feedback: ScenarioFeedback
    created_at: datetime


@router.get("", response_model=list[PracticeAttemptOut])
async def list_mine(
    session: AsyncSession = Depends(get_neo4j_session), user: UserOut = Depends(current_user)
) -> list[PracticeAttemptOut]:
    return [PracticeAttemptOut(**row) for row in await repo.list_mine(session, user.id)]


@router.delete("/{attempt_id}", status_code=204)
async def delete(
    attempt_id: str, session: AsyncSession = Depends(get_neo4j_session), user: UserOut = Depends(current_user)
) -> None:
    if not await repo.delete(session, user_id=user.id, attempt_id=attempt_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found")
