"""In-app notifications for the signed-in person (only their own)."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from neo4j import AsyncSession

from app.auth import current_user
from app.graph.driver import get_neo4j_session
from app.graph.repositories import peer_feedback as repo
from app.schemas.peer_feedback import NotificationOut, UnreadCount
from app.schemas.user import UserOut

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", response_model=list[NotificationOut])
async def list_notifications(
    session: AsyncSession = Depends(get_neo4j_session), user: UserOut = Depends(current_user)
) -> list[NotificationOut]:
    return [NotificationOut(**row) for row in await repo.notifications(session, user.id)]


@router.get("/unread-count", response_model=UnreadCount)
async def unread_count(
    session: AsyncSession = Depends(get_neo4j_session), user: UserOut = Depends(current_user)
) -> UnreadCount:
    """Polled by the header bell; one small count query."""
    return UnreadCount(unread=await repo.unread_count(session, user.id))


@router.post("/{notification_id}/read", status_code=204)
async def mark_read(
    notification_id: str,
    session: AsyncSession = Depends(get_neo4j_session),
    user: UserOut = Depends(current_user),
) -> None:
    await repo.mark_read(session, user.id, notification_id)


@router.post("/read-all", status_code=204)
async def mark_all_read(
    session: AsyncSession = Depends(get_neo4j_session), user: UserOut = Depends(current_user)
) -> None:
    await repo.mark_read(session, user.id)
