"""Short-lived browser tokens for OpenAI Realtime sessions."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class FindingOut(BaseModel):
    """An examination image or sound the patient may show in the call (show_finding)."""

    kind: str = Field(..., description="image or sound")
    title: str
    url: str
    credit: str | None = Field(None, description="Source and licence of an openly licensed seed image")


class RealtimeTokenResponse(BaseModel):
    """Token and settings the browser needs to open the WebRTC call."""

    client_secret: str = Field(..., description="Ephemeral token for the browser")
    expires_at: datetime = Field(..., description="When the token stops working")
    webrtc_url: str = Field(..., description="OpenAI Realtime WebRTC endpoint URL")
    deployment: str = Field(..., description="Realtime model name")
    voice: str = Field(..., description="Voice ID (e.g. 'alloy', 'verse')")
    duration_minutes: int | None = Field(
        None, description="Planned length; the browser sends the time-up notice 1 minute before"
    )
    findings: dict[str, FindingOut] = Field(
        default_factory=dict, description="Finding id (as the model knows it) -> what to show"
    )


class TranscriptionTokenRequest(BaseModel):
    """Input to POST /practice/transcription-token."""

    case_id: str | None = Field(None, pattern=r"^[a-z0-9-]{1,80}$", description="Patient case being practised")


class TranscriptionTokenResponse(BaseModel):
    """Short-lived token for a transcription-only Realtime session."""

    client_secret: str = Field(..., description="Ephemeral token for the browser")
    expires_at: datetime
    webrtc_url: str
