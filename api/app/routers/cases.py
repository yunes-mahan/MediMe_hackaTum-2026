"""Patient cases for students: browse, pick at random, read the chart.

Never returns facts, the solution or the checklist (see schemas/patient_case.py).
"""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, Query, status
from neo4j import AsyncSession
from openai import OpenAIError
from pydantic import BaseModel, Field, ValidationError

from app.services import ai_key
from app.graph.driver import get_neo4j_session
from app.auth import current_user
from app.graph.repositories import patient_case as repo
from app.graph.repositories import practice_attempt
from app.schemas.user import UserOut
from app.schemas.patient_case import CaseChart, CaseSummary, ScenarioOut, SpecialtyOut, TaskOut
from app.services import scenario_feedback
from app.services.openai_client import get_openai_client

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/cases", tags=["cases"])

_KEY = r"^[a-z0-9-]{1,80}$"


class RandomCase(BaseModel):
    id: str


class ScenarioAnswerIn(BaseModel):
    answer: str = Field(..., min_length=3, max_length=3000)


@router.get("/specialties", response_model=list[SpecialtyOut])
async def specialties(session: AsyncSession = Depends(get_neo4j_session)) -> list[SpecialtyOut]:
    return await repo.list_specialties(session)


@router.get("/tasks", response_model=list[TaskOut])
async def tasks(session: AsyncSession = Depends(get_neo4j_session)) -> list[TaskOut]:
    return await repo.list_tasks(session)


@router.get("", response_model=list[CaseSummary])
async def list_cases(
    specialty: str | None = Query(None, pattern=_KEY),
    task: str | None = Query(None, pattern=_KEY),
    session: AsyncSession = Depends(get_neo4j_session),
) -> list[CaseSummary]:
    return await repo.list_cases(session, specialty=specialty, task=task)


@router.get("/random", response_model=RandomCase)
async def random_case(
    specialty: str | None = Query(None, pattern=_KEY),
    task: str | None = Query(None, pattern=_KEY),
    session: AsyncSession = Depends(get_neo4j_session),
) -> RandomCase:
    case_id = await repo.random_case_id(session, specialty=specialty, task=task)
    if case_id is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No case matches this choice")
    return RandomCase(id=case_id)


@router.get("/{case_id}", response_model=CaseChart)
async def chart(case_id: str, session: AsyncSession = Depends(get_neo4j_session)) -> CaseChart:
    """What the student sees before the call."""
    found = await repo.get_chart(session, case_id)
    if found is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Case not found")
    return found


@router.get("/{case_id}/scenarios", response_model=list[ScenarioOut])
async def scenarios(case_id: str, session: AsyncSession = Depends(get_neo4j_session)) -> list[ScenarioOut]:
    """Practice moments of this case, without the expected points."""
    return await repo.list_scenarios(session, case_id)


@router.post("/{case_id}/scenarios/{scenario_id}/feedback", response_model=scenario_feedback.ScenarioFeedback)
async def scenario_answer(
    case_id: str,
    scenario_id: str,
    body: ScenarioAnswerIn,
    session: AsyncSession = Depends(get_neo4j_session),
    user: UserOut = Depends(current_user),
) -> scenario_feedback.ScenarioFeedback:
    """Grades the answer and keeps it in the student's history (for their keep time)."""
    chart = await repo.get_chart(session, case_id)
    scenario = await repo.get_scenario(session, case_id, scenario_id) if chart else None
    if chart is None or scenario is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Scenario not found")
    if ai_key.missing():
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Feedback is not set up yet: an admin adds the OpenAI API key under Manage → AI key.")
    try:
        feedback = await scenario_feedback.grade(
            get_openai_client(), scenario, body.answer.strip(), language=chart.language, case_title=chart.title
        )
    except (OpenAIError, ValidationError, ValueError, RuntimeError) as exc:
        logger.exception("Scenario feedback failed for %s/%s", case_id, scenario_id)
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Could not create the feedback. Please try again.") from exc
    await practice_attempt.save(
        session, user_id=user.id, case_id=case_id, scenario_id=scenario_id, answer=body.answer.strip(),
        feedback=feedback.model_dump(), retention_days=user.retention_days,
    )
    return feedback
