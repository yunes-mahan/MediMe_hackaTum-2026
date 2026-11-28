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


class GraphCertificateStatus(BaseModel):
    """The certificate the API signs in to Microsoft Graph with (invitations, account changes)."""

    ok: bool = Field(..., description="Graph sign-in works right now")
    thumbprint: str | None = Field(None, description="SHA-1 of the version in use, as shown in the Entra portal")
    expires_on: datetime | None = None
    renewal_waiting: bool = Field(False, description="A renewed version exists but is not uploaded to the app registration")
    renewal_thumbprint: str | None = None
    warning: str | None = None
    error: str | None = Field(None, description="Why sign-in fails; never holds a token")
