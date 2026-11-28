"""The signed-in person's past live interviews."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.interview_feedback import InterviewFeedbackResponse
from app.schemas.language import Language
from app.schemas.session import TranscriptLineIn


class HistoryItem(BaseModel):
    id: str
    started_at: datetime
    duration_ms: int | None = None
    language: Language | None = None
    company_name: str | None = None
    role_title: str | None = None
    interviewer_name: str | None = None
    has_report: bool
    has_recording: bool
    expires_at: datetime | None = Field(None, description="Deleted after this; null = until the owner deletes it")


class HistoryDetail(HistoryItem):
    transcript: list[TranscriptLineIn]
    report: InterviewFeedbackResponse | None = Field(None, description="The saved report; never generated here")


class RecordingUploadIn(BaseModel):
    size: int = Field(..., gt=0, description="Bytes the browser will upload")
    content_type: str = Field(..., max_length=100, description="e.g. video/webm;codecs=vp8,opus")


class RecordingUploadOut(BaseModel):
    upload_url: str = Field(..., description="PUT the file here within 15 minutes")
    headers: dict[str, str] = Field(..., description="Send these headers with the PUT")


class RecordingViewOut(BaseModel):
    url: str = Field(..., description="Read-only, this recording only, valid 15 minutes")
    content_type: str | None = None
