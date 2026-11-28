"""History: the signed-in person's own past interviews (never anyone else's)."""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from neo4j import AsyncSession

from app.auth import current_user
from app.graph.driver import get_neo4j_session
from app.graph.repositories import history as repo
from app.routers.session import _with_question_details
from app.schemas.history import (
    HistoryDetail,
    HistoryItem,
    RecordingUploadIn,
    RecordingUploadOut,
    RecordingViewOut,
)
from app.schemas.user import UserOut
from app.services import recordings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/history", tags=["history"])


def _not_found() -> HTTPException:
    # 404 also for other people's interviews, so their existence is not revealed.
    return HTTPException(status.HTTP_404_NOT_FOUND, "Interview not found")


@router.get("", response_model=list[HistoryItem])
async def list_history(
    session: AsyncSession = Depends(get_neo4j_session), user: UserOut = Depends(current_user)
) -> list[HistoryItem]:
    return [HistoryItem(**row) for row in await repo.list_for_user(session, user.id)]


@router.get("/{session_id}", response_model=HistoryDetail)
async def get_history_item(
    session_id: str,
    session: AsyncSession = Depends(get_neo4j_session),
    user: UserOut = Depends(current_user),
) -> HistoryDetail:
    row = await repo.get_for_user(session, user.id, session_id)
    if row is None:
        raise _not_found()
    feedback_json = row.pop("feedback_json")
    row.pop("recording_blob")
    row.pop("recording_type", None)
    # The report saved after the call, with its images and follow-ups; no AI request.
    report = await _with_question_details(session, session_id, feedback_json) if feedback_json else None
    return HistoryDetail(**row, report=report)


@router.delete("/{session_id}", status_code=204)
async def delete_history_item(
    session_id: str,
    session: AsyncSession = Depends(get_neo4j_session),
    user: UserOut = Depends(current_user),
) -> None:
    deleted, blob = await repo.delete_for_user(session, user.id, session_id)
    if not deleted:
        raise _not_found()
    if blob:
        try:
            await recordings.delete_recording(blob)
        except Exception:
            # The interview is gone already; the cleanup removes the orphaned recording.
            logger.exception("Could not delete recording %s; left for the cleanup", blob)


@router.post("/{session_id}/recording/upload-url", response_model=RecordingUploadOut)
async def recording_upload_url(
    session_id: str,
    body: RecordingUploadIn,
    session: AsyncSession = Depends(get_neo4j_session),
    user: UserOut = Depends(current_user),
) -> RecordingUploadOut:
    """Opt-in: only called when the person clicks "Save recording in my history"."""
    if await repo.get_for_user(session, user.id, session_id) is None:
        raise _not_found()
    content_type = body.content_type.split(";")[0].strip().lower()
    if body.size > recordings.MAX_BYTES:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "The recording is larger than 500 MB.")
    if content_type not in recordings.ALLOWED_TYPES:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "This browser's recording format is not supported.")
    url = await recordings.upload_link(recordings.blob_name(user.id, session_id))
    return RecordingUploadOut(
        upload_url=url, headers={"x-ms-blob-type": "BlockBlob", "Content-Type": body.content_type}
    )


@router.post("/{session_id}/recording/complete", response_model=HistoryItem)
async def recording_complete(
    session_id: str,
    session: AsyncSession = Depends(get_neo4j_session),
    user: UserOut = Depends(current_user),
) -> HistoryItem:
    """Checks the uploaded file; only a valid recording is attached to the interview."""
    if await repo.get_for_user(session, user.id, session_id) is None:
        raise _not_found()
    name = recordings.blob_name(user.id, session_id)
    try:
        stored = await recordings.verify(name)
    except recordings.RecordingRejected as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    if not await repo.set_recording(
        session, user.id, session_id, blob=name, size=stored.size, content_type=stored.content_type
    ):
        await recordings.delete_recording(name)  # interview deleted or expired meanwhile
        raise _not_found()
    row = await repo.get_for_user(session, user.id, session_id)
    for key in ("transcript", "feedback_json", "recording_blob"):
        row.pop(key, None)
    return HistoryItem(**row)


@router.get("/{session_id}/recording/view-url", response_model=RecordingViewOut)
async def recording_view_url(
    session_id: str,
    session: AsyncSession = Depends(get_neo4j_session),
    user: UserOut = Depends(current_user),
) -> RecordingViewOut:
    row = await repo.get_for_user(session, user.id, session_id)
    if row is None or not row.get("recording_blob"):
        raise _not_found()
    return RecordingViewOut(url=await recordings.view_link(row["recording_blob"]), content_type=row.get("recording_type"))
