"""Share a patient conversation with a tutor (feedback or exam); tutors review it.

The tutor sees the transcript, the AI feedback, the case with its solution and
checklist, and answers with stars and a comment (feedback) or a score from 0 to
100 and a comment (exam). Only the owner shares; only the asked tutor reviews.
"""
from __future__ import annotations

import json
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from neo4j import AsyncSession
from pydantic import BaseModel, Field, model_validator

from app.auth import current_user
from app.graph.driver import get_neo4j_session
from app.graph.repositories import patient_case as case_repo
from app.graph.repositories import patient_share as repo
from app.schemas.patient_case import CaseFull
from app.schemas.call import TranscriptLineIn
from app.schemas.user import UserOut
from app.services import recordings
from app.services.case_feedback import PASS_SCORE, CaseFeedback

router = APIRouter(tags=["share with tutor"])
Purpose = Literal["feedback", "exam"]


class Tutor(BaseModel):
    id: str
    name: str | None
    email: str | None
    role: str


class ShareIn(BaseModel):
    reviewer_id: str = Field(..., max_length=100)
    purpose: Purpose = "feedback"


class ShareOut(BaseModel):
    id: str
    reviewer_id: str
    reviewer_name: str | None = None
    status: Literal["open", "answered", "declined", "withdrawn"]
    purpose: Purpose
    rating: int | None = None
    exam_score: int | None = None
    feedback: str | None = None
    created_at: datetime
    answered_at: datetime | None = None


class ReviewItem(BaseModel):
    session_id: str
    student_name: str | None
    case_id: str
    case_title: str
    patient_name: str
    started_at: datetime
    ai_score: int | None
    request: ShareOut


class ReviewDetail(BaseModel):
    session_id: str
    student_name: str | None
    language: str
    started_at: datetime
    case: CaseFull
    transcript: list[TranscriptLineIn]
    ai_feedback: CaseFeedback | None
    request: ShareOut
    recording_url: str | None = Field(None, description="Read link for the call recording, if the student saved one")
    recording_type: str | None = None


class ReviewIn(BaseModel):
    feedback: str = Field(..., min_length=1, max_length=5000)
    rating: int | None = Field(None, ge=1, le=5, description="Feedback: 1 to 5 stars")
    exam_score: int | None = Field(None, ge=0, le=100, description="Exam: score from 0 to 100")

    @model_validator(mode="after")
    def _one_grade(self):
        if (self.rating is None) == (self.exam_score is None):
            raise ValueError("give either rating (feedback) or exam_score (exam)")
        return self


def _not_found() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, "Conversation not found")


def _share(row: dict) -> ShareOut:
    return ShareOut(**{**row, "purpose": row.get("purpose") or "feedback"})


@router.get("/tutors", response_model=list[Tutor])
async def tutors(
    q: str = Query("", max_length=100),
    session: AsyncSession = Depends(get_neo4j_session),
    user: UserOut = Depends(current_user),
) -> list[Tutor]:
    return [Tutor(**r) for r in await repo.search_tutors(session, user.id, q)]


@router.get("/patient-sessions/{session_id}/shares", response_model=list[ShareOut])
async def list_shares(
    session_id: str, session: AsyncSession = Depends(get_neo4j_session), user: UserOut = Depends(current_user)
) -> list[ShareOut]:
    rows = await repo.list_shares(session, owner=user.id, session_id=session_id)
    if rows is None:
        raise _not_found()
    return [_share(r) for r in rows]


@router.post("/patient-sessions/{session_id}/shares", status_code=201, response_model=ShareOut)
async def share(
    session_id: str, body: ShareIn, session: AsyncSession = Depends(get_neo4j_session),
    user: UserOut = Depends(current_user),
) -> ShareOut:
    try:
        row = await repo.share(session, owner=user.id, session_id=session_id, reviewer_id=body.reviewer_id,
                               purpose=body.purpose)
    except repo.NotFound:
        raise _not_found() from None
    except repo.Refused as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    return _share(row)


@router.delete("/patient-sessions/{session_id}/shares/{request_id}", status_code=204)
async def withdraw(
    session_id: str, request_id: str, session: AsyncSession = Depends(get_neo4j_session),
    user: UserOut = Depends(current_user),
) -> None:
    if not await repo.withdraw(session, owner=user.id, session_id=session_id, request_id=request_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No open request to withdraw")


@router.get("/reviews", response_model=list[ReviewItem])
async def reviews(
    session: AsyncSession = Depends(get_neo4j_session), user: UserOut = Depends(current_user)
) -> list[ReviewItem]:
    return [ReviewItem(**{**r, "request": _share(r["request"])}) for r in await repo.list_reviews(session, user.id)]


@router.get("/reviews/{session_id}", response_model=ReviewDetail)
async def review(
    session_id: str, session: AsyncSession = Depends(get_neo4j_session), user: UserOut = Depends(current_user)
) -> ReviewDetail:
    row = await repo.review(session, user.id, session_id)
    if row is None:
        raise _not_found()
    case = await case_repo.get_full(session, row["case_id"])
    if case is None:
        raise _not_found()
    return ReviewDetail(
        session_id=session_id, student_name=row["student_name"], language=row["language"],
        started_at=row["started_at"], case=case,
        transcript=[TranscriptLineIn(**line) for line in json.loads(row["transcript_json"])],
        ai_feedback=CaseFeedback(**json.loads(row["feedback_json"])) if row["feedback_json"] else None,
        request=_share(row["request"]),
        recording_url=recordings.view_link(row["recording_name"]) if row.get("recording_name") else None,
        recording_type=row.get("recording_type"),
    )


@router.put("/reviews/{session_id}", response_model=ShareOut)
async def answer(
    session_id: str, body: ReviewIn, session: AsyncSession = Depends(get_neo4j_session),
    user: UserOut = Depends(current_user),
) -> ShareOut:
    row = await repo.review(session, user.id, session_id)
    if row is None:
        raise _not_found()
    purpose = row["request"].get("purpose") or "feedback"
    if (purpose == "exam") != (body.exam_score is not None):
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            "An exam needs a score from 0 to 100; feedback needs 1 to 5 stars")
    try:
        updated = await repo.answer(session, me=user.id, session_id=session_id, rating=body.rating,
                                    exam_score=body.exam_score, feedback=body.feedback.strip(), pass_score=PASS_SCORE)
    except repo.NotFound:
        raise _not_found() from None
    return _share({**updated, "reviewer_name": user.name})


@router.post("/reviews/{session_id}/decline", status_code=204)
async def decline(
    session_id: str, session: AsyncSession = Depends(get_neo4j_session), user: UserOut = Depends(current_user)
) -> None:
    try:
        await repo.decline(session, me=user.id, session_id=session_id)
    except repo.NotFound:
        raise _not_found() from None
