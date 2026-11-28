"""A finished voice call as the browser sends it: end reason, length, transcript."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

EndReason = Literal["completed", "user_left", "connection_lost", "patient_left"]


class TranscriptLineIn(BaseModel):
    """One turn of the call, as recorded by the browser."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(..., max_length=100, description="Realtime conversation item id")
    role: Literal["user", "assistant"]
    text: str = Field(..., max_length=10_000)
    interrupted: bool = False
    started_at_ms: int | None = Field(None, ge=0, description="ms since the call connected")
    ended_at_ms: int | None = Field(None, ge=0)


class CallEndIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    end_reason: EndReason = Field(
        ...,
        description="'completed' = ended normally, 'user_left' = student left, 'connection_lost' = dropped, "
        "'patient_left' = the patient left because of inappropriate behaviour",
    )
    duration_ms: int = Field(..., ge=0, le=4 * 60 * 60 * 1000)
    transcript: list[TranscriptLineIn] = Field(..., max_length=1000)


class CallEndOut(BaseModel):
    session_id: str
    ended_at: datetime
    end_reason: EndReason
    already_ended: bool = Field(..., description="True if an earlier request already saved this call")
