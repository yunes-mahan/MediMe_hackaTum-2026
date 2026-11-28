"""Interview tip videos: general ones and per company."""
from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from app.schemas.contribute import Name, ShortText
from app.services.guide_videos import MAX_VIDEO_BYTES

PosterType = Literal["image/jpeg", "image/png"]


class VideoOut(BaseModel):
    id: str
    title: str
    description: str | None = None
    company: str | None = Field(None, description="None = general video")
    duration_s: float
    width: int
    height: int
    poster_url: str = Field(..., description="Read-only link, the same within the hour (cacheable)")


class VideoAdminOut(VideoOut):
    size_bytes: int
    uploaded_by: str | None = Field(None, description="Name of the admin who uploaded it")
    created_at: datetime | None = None


class VideoCreateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Name
    description: ShortText = None
    company: Annotated[str | None, Field(max_length=100)] = Field(None, description="Existing company; None = general")
    duration_s: float = Field(..., gt=0, le=2 * 60 * 60)
    width: int = Field(..., gt=0, le=8192)
    height: int = Field(..., gt=0, le=8192)
    size_bytes: int = Field(..., gt=0, le=MAX_VIDEO_BYTES)
    content_type: Literal["video/mp4"]
    poster_type: PosterType
    consent: Literal[True] = Field(..., description="The people in the video agreed to it being shared")


class UploadTarget(BaseModel):
    url: str
    headers: dict[str, str]


class VideoCreated(BaseModel):
    id: str
    video: UploadTarget
    poster: UploadTarget


class PosterReplaceIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    poster_type: PosterType


class PosterUpload(BaseModel):
    poster_blob: str
    upload: UploadTarget


class PosterCompleteIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    poster_blob: Annotated[str, Field(pattern=r"^[0-9a-f-]{36}-poster-[0-9a-f]{8}\.(jpg|png)$"), AfterValidator(str.strip)]


class PlayOut(BaseModel):
    url: str
