"""Schemas for web research jobs."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class ResearchJobOut(BaseModel):
    id: str
    status: Literal["running", "done", "failed", "cancelled"]
    role_id: str
    role_title: str
    company: str
    found: int = Field(..., description="Questions the model returned")
    saved: int = Field(..., description="New unverified questions added after filtering")
    merged: int = Field(0, description="Found questions that matched existing ones (extra report)")
    pages: int = Field(0, description="Web pages the search looked at")
    dropped: dict[str, int] = Field(
        default_factory=dict,
        description="Found but not saved, per reason: generic, other_role, unverified_source, low_confidence",
    )
    error: str | None = Field(None, description="User-facing reason if the job failed")
    created_at: datetime
    finished_at: datetime | None
