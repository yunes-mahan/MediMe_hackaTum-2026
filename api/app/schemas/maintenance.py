"""Admin view of the data cleanup runs."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

CleanupSource = Literal["job", "api"]


class CleanupRunOut(BaseModel):
    id: str
    source: CleanupSource = Field(..., description="job = nightly job, api = inside the running API")
    started_at: datetime
    duration_ms: int
    status: Literal["ok", "failed"]
    expired_sessions: int = 0
    deleted_recordings: int = 0
    orphaned_recordings: int = 0
    old_notifications: int = 0
    error: str | None = Field(None, description="Error type and message when failed")


class CleanupStatus(BaseModel):
    runs: list[CleanupRunOut] = Field(..., description="Newest first")
    last_success_at: datetime | None = None
    # A successful run is expected at least nightly.
    overdue: bool = Field(..., description="No successful run in the last 48 hours")
