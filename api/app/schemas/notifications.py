"""In-app notifications about shared patient conversations."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

NotificationKind = Literal["asked", "answered", "declined"]


class NotificationOut(BaseModel):
    id: str
    kind: NotificationKind
    session_id: str
    actor_name: str | None = Field(None, description="Who shared or reviewed; null = removed account")
    case_title: str | None = None
    rating: int | None = Field(None, description="Stars of the review, for 'answered'")
    exam_score: int | None = Field(None, description="Exam score of the review, for 'answered' exams")
    created_at: datetime
    read: bool


class UnreadCount(BaseModel):
    unread: int
