"""Feedback from colleagues: the owner asks, the asked colleague sees that one interview and answers."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from neo4j import AsyncSession

from app.auth import current_user
from app.graph.driver import get_neo4j_session
from app.graph.repositories import history as history_repo
from app.graph.repositories import peer_feedback as repo
from app.routers.session import _with_question_details
from app.schemas.history import RecordingViewOut
from app.schemas.peer_feedback import (
    FeedbackIn,
    FeedbackRequestIn,
    FeedbackRequestOut,
    MyRequest,
    Person,
    SharedDetail,
    SharedItem,
)
from app.schemas.user import UserOut
from app.services import recordings

router = APIRouter(tags=["peer feedback"])


def _not_found() -> HTTPException:
    # Same answer as History: whether the interview exists is not revealed.
    return HTTPException(status.HTTP_404_NOT_FOUND, "Interview not found")


@router.get("/people", response_model=list[Person])
async def search_people(
    q: str = Query(..., min_length=2, max_length=100),
    session: AsyncSession = Depends(get_neo4j_session),
    user: UserOut = Depends(current_user),
) -> list[Person]:
    """Colleagues to ask: active accounts whose name or email contains q."""
    return [Person(**row) for row in await repo.search_people(session, user.id, q)]


# ---------- Owner ----------

@router.get("/history/{session_id}/feedback-requests", response_model=list[FeedbackRequestOut])
async def list_requests(
    session_id: str,
    session: AsyncSession = Depends(get_neo4j_session),
    user: UserOut = Depends(current_user),
) -> list[FeedbackRequestOut]:
    rows = await repo.list_for_interview(session, user.id, session_id)
    if rows is None:
        raise _not_found()
    return [FeedbackRequestOut(**row) for row in rows]


@router.post("/history/{session_id}/feedback-requests", response_model=FeedbackRequestOut, status_code=201)
async def ask_colleague(
    session_id: str,
    body: FeedbackRequestIn,
    session: AsyncSession = Depends(get_neo4j_session),
    user: UserOut = Depends(current_user),
) -> FeedbackRequestOut:
    try:
        row = await session.execute_write(repo.create_request, user.id, session_id, body.reviewer_id)
    except repo.NotFound:
        raise _not_found() from None
    except repo.Refused as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from None
    return FeedbackRequestOut(**row)


@router.delete("/history/{session_id}/feedback-requests/{request_id}", status_code=204)
async def withdraw_request(
    session_id: str,
    request_id: str,
    session: AsyncSession = Depends(get_neo4j_session),
    user: UserOut = Depends(current_user),
) -> None:
    if not await repo.withdraw(session, user.id, session_id, request_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Request not found")


# ---------- Asked colleague ----------

@router.get("/shared", response_model=list[SharedItem])
async def shared_with_me(
    session: AsyncSession = Depends(get_neo4j_session), user: UserOut = Depends(current_user)
) -> list[SharedItem]:
    return [SharedItem(**row) for row in await repo.list_received(session, user.id)]


@router.get("/shared/{session_id}", response_model=SharedDetail)
async def shared_interview(
    session_id: str,
    session: AsyncSession = Depends(get_neo4j_session),
    user: UserOut = Depends(current_user),
) -> SharedDetail:
    grant = await repo.my_request(session, user.id, session_id)
    if grant is None:
        raise _not_found()
    # The owner's view of the interview, read with the owner's id once access is established.
    row = await history_repo.get_for_user(session, grant["owner_id"], session_id)
    if row is None:
        raise _not_found()
    feedback_json = row.pop("feedback_json")
    row.pop("recording_blob")
    row.pop("recording_type", None)
    report = await _with_question_details(session, session_id, feedback_json) if feedback_json else None
    return SharedDetail(**row, report=report, owner_name=grant["owner_name"], request=MyRequest(**grant["request"]))


@router.get("/shared/{session_id}/recording/view-url", response_model=RecordingViewOut)
async def shared_recording(
    session_id: str,
    session: AsyncSession = Depends(get_neo4j_session),
    user: UserOut = Depends(current_user),
) -> RecordingViewOut:
    grant = await repo.my_request(session, user.id, session_id)
    row = await history_repo.get_for_user(session, grant["owner_id"], session_id) if grant else None
    if row is None or not row.get("recording_blob"):
        raise _not_found()
    return RecordingViewOut(url=await recordings.view_link(row["recording_blob"]), content_type=row.get("recording_type"))


@router.put("/shared/{session_id}/feedback", response_model=MyRequest)
async def give_feedback(
    session_id: str,
    body: FeedbackIn,
    session: AsyncSession = Depends(get_neo4j_session),
    user: UserOut = Depends(current_user),
) -> MyRequest:
    try:
        return MyRequest(**await repo.answer(session, user.id, session_id, body.rating, body.feedback))
    except repo.NotFound:
        raise _not_found() from None


@router.post("/shared/{session_id}/decline", status_code=204)
async def decline_request(
    session_id: str,
    session: AsyncSession = Depends(get_neo4j_session),
    user: UserOut = Depends(current_user),
) -> None:
    try:
        await repo.decline(session, user.id, session_id)
    except repo.NotFound:
        raise _not_found() from None
    except repo.Refused as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from None
