"""Schemas for the Realtime API session bootstrap."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class RealtimeTokenRequest(BaseModel):
    """Input to POST /session/realtime-token."""

    session_id: str = Field(..., description="Session ID returned by /session/start")


class QuestionMaterial(BaseModel):
    """What a question shows the candidate in the live call: an image and/or code."""

    image_id: str | None = Field(None, description="GET /images/{id}")
    code: str | None = Field(None, description="Shown as text, verbatim; never run")
    code_language: str | None = None


class RealtimeTokenResponse(BaseModel):
    """Short-lived token + context the browser needs to open the WebRTC session."""

    client_secret: str = Field(..., description="Ephemeral token for the browser")
    expires_at: datetime = Field(..., description="When the token stops working")
    webrtc_url: str = Field(..., description="Azure Realtime WebRTC endpoint URL")
    deployment: str = Field(..., description="Deployment name (model identifier)")
    voice: str = Field(..., description="Voice ID (e.g. 'alloy', 'verse')")
    duration_minutes: int | None = Field(
        None, description="Planned length; the browser sends the time-up notice 1 minute before"
    )
    question_materials: dict[int, QuestionMaterial] = Field(
        default_factory=dict,
        description="Question position -> what show_material puts on the main stage",
    )


class TranscriptionTokenRequest(BaseModel):
    """Input to POST /practice/transcription-token."""

    role_id: str | None = Field(
        None, description="Role being practiced (gives the transcriber context); none when recording notes"
    )
    project_id: str | None = None


class TranscriptionTokenResponse(BaseModel):
    """Short-lived token for a transcription-only Realtime session."""

    client_secret: str = Field(..., description="Ephemeral token for the browser")
    expires_at: datetime
    webrtc_url: str
