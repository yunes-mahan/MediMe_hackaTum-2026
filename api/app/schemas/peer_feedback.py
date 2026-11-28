"""Feedback from colleagues on a live interview, and in-app notifications."""
from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, Field

from app.schemas.history import HistoryDetail

MAX_REQUESTS_PER_INTERVIEW = 5

RequestStatus = Literal["open", "answered", "declined"]
NotificationKind = Literal["asked", "answered", "declined"]

FeedbackText = Annotated[str, AfterValidator(str.strip), Field(min_length=20, max_length=5000)]
# Overall performance in the interview, 1 to 5 stars.
Rating = Annotated[int, Field(ge=1, le=5)]


class Person(BaseModel):
    """A colleague suggested when asking for feedback."""

    id: str
    name: str | None
    email: str | None


class FeedbackRequestIn(BaseModel):
    reviewer_id: str = Field(..., min_length=1, max_length=100)


class FeedbackRequestOut(BaseModel):
    """One request as the interview's owner sees it."""

    id: str
    reviewer_id: str
    reviewer_name: str | None = Field(None, description="null = the colleague's account was removed")
    status: RequestStatus
    rating: int | None = Field(None, description="null = not answered, or answered before ratings existed")
    feedback: str | None = None
    created_at: datetime
    answered_at: datetime | None = None
    edited_at: datetime | None = None


class MyRequest(BaseModel):
    """The asked colleague's own request on a shared interview."""

    id: str
    status: RequestStatus
    rating: int | None = Field(None, description="null = not answered, or answered before ratings existed")
    feedback: str | None = None
    created_at: datetime
    answered_at: datetime | None = None
    edited_at: datetime | None = None


class SharedItem(BaseModel):
    """An interview someone asked me about ("Shared with me")."""

    session_id: str
    owner_name: str | None
    company_name: str | None = None
    role_title: str | None = None
    started_at: datetime
    request: MyRequest


class SharedDetail(HistoryDetail):
    owner_name: str | None
    request: MyRequest


class FeedbackIn(BaseModel):
    rating: Rating
    feedback: FeedbackText


class NotificationOut(BaseModel):
    id: str
    kind: NotificationKind
    session_id: str
    actor_name: str | None = Field(None, description="Who asked or answered; null = removed account")
    company_name: str | None = None
    role_title: str | None = None
    rating: int | None = Field(None, description="Current stars of the answer, for 'answered'")
    created_at: datetime
    read: bool


class UnreadCount(BaseModel):
    unread: int
