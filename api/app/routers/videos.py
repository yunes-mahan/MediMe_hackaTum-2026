"""Tip videos: everyone signed in watches; admins (or people with the video permissions) add and remove."""
from __future__ import annotations

import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from neo4j import AsyncSession

from app.auth import require, require_any
from app.graph.driver import get_neo4j_session
from app.graph.repositories import activity
from app.graph.repositories import videos as repo
from app.schemas.user import UserOut
from app.schemas.videos import (
    FeaturedIn,
    YouTubeIn,
    PlayOut,
    PosterCompleteIn,
    PosterReplaceIn,
    PosterUpload,
    UploadTarget,
    VideoAdminOut,
    VideoCreated,
    VideoCreateIn,
    VideoOut,
)
from app.services import guide_videos

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/videos", tags=["videos"])
# Each endpoint declares the permission it needs: Add videos or Remove videos.
admin_router = APIRouter(prefix="/admin/videos", tags=["videos"])
VIDEO_PERMISSIONS = ("videos.add", "videos.remove")

_EXT = {"image/jpeg": "jpg", "image/png": "png"}


def _target(url: str, content_type: str) -> UploadTarget:
    return UploadTarget(url=url, headers={"Content-Type": content_type})


async def _out(row: dict, model=VideoOut):
    if row.get("source") == "youtube":
        return model(**{**row, "size_bytes": row.get("size_bytes") or 0},
                     poster_url=guide_videos.youtube_poster(row["youtube_id"]))
    return model(**row, poster_url=await guide_videos.poster_link(row["poster_blob"]))


def youtube_embed(youtube_id: str) -> str:
    """Privacy-enhanced embed: YouTube sets no cookies until the video plays."""
    return f"https://www.youtube-nocookie.com/embed/{youtube_id}?autoplay=1&rel=0"


def _not_found() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, "Video not found")


@router.get("", response_model=list[VideoOut])
async def list_videos(session: AsyncSession = Depends(get_neo4j_session)) -> list[VideoOut]:
    """Preview images and titles only: the video itself loads after Play."""
    return [await _out(row) for row in await repo.list_videos(session)]


@router.post("/{video_id}/play", response_model=PlayOut)
async def play(video_id: str, session: AsyncSession = Depends(get_neo4j_session)) -> PlayOut:
    row = await repo.get(session, video_id)
    if row is None:
        raise _not_found()
    if row.get("source") == "youtube":
        return PlayOut(url=youtube_embed(row["youtube_id"]))
    return PlayOut(url=await guide_videos.play_link(row["video_blob"]))


# ---------- Admins ----------


@admin_router.get("", response_model=list[VideoAdminOut])
async def list_all(
    session: AsyncSession = Depends(get_neo4j_session), user: UserOut = Depends(require_any(*VIDEO_PERMISSIONS))
) -> list[VideoAdminOut]:
    return [await _out(row, VideoAdminOut) for row in await repo.list_videos(session)]


@admin_router.post("", status_code=201, response_model=VideoCreated)
async def create(
    body: VideoCreateIn,
    session: AsyncSession = Depends(get_neo4j_session),
    admin: UserOut = Depends(require("videos.add")),
) -> VideoCreated:
    """Step 1: a hidden entry and two upload links (video and preview image)."""
    video_id = str(uuid.uuid4())
    video_blob = guide_videos.video_blob(video_id)
    poster_blob = guide_videos.poster_blob(video_id, _EXT[body.poster_type])
    await repo.create_pending(
        session,
        video_id=video_id,
        title=body.title,
        description=body.description,
        duration_s=body.duration_s,
        width=body.width,
        height=body.height,
        size_bytes=body.size_bytes,
        video_blob=video_blob,
        poster_blob=poster_blob,
        uploaded_by=admin.id,
        consent_confirmed_by=admin.id,
    )
    return VideoCreated(
        id=video_id,
        video=_target(await guide_videos.upload_link(video_blob), body.content_type),
        poster=_target(await guide_videos.upload_link(poster_blob), body.poster_type),
    )


@admin_router.post("/youtube", status_code=201, response_model=VideoAdminOut)
async def add_youtube(
    body: YouTubeIn,
    session: AsyncSession = Depends(get_neo4j_session),
    admin: UserOut = Depends(require("videos.add")),
) -> VideoAdminOut:
    """A YouTube video by link: nothing is uploaded; it plays in a privacy-enhanced embed."""
    yt = guide_videos.youtube_id(body.url)
    if yt is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "This is not a YouTube video link.")
    video_id = str(uuid.uuid4())
    await repo.create_youtube(session, video_id=video_id, youtube_id=yt, title=body.title,
                              description=body.description, uploaded_by=admin.id)
    await activity.record(session, actor_id=admin.id, action="video.add", item_kind="video", item_id=video_id,
                          item_label=body.title)
    return await _out(await repo.get(session, video_id), VideoAdminOut)


@admin_router.post("/{video_id}/featured", response_model=VideoAdminOut)
async def set_featured(
    video_id: str,
    body: FeaturedIn,
    session: AsyncSession = Depends(get_neo4j_session),
    admin: UserOut = Depends(require("videos.add")),
) -> VideoAdminOut:
    """Show this video in Start here on the home page (at most one), or stop showing it."""
    if not await repo.set_featured(session, video_id, body.featured):
        raise _not_found()
    row = await repo.get(session, video_id)
    await activity.record(session, actor_id=admin.id, action="video.featured" if body.featured else "video.unfeatured",
                          item_kind="video", item_id=video_id, item_label=row["title"])
    return await _out(row, VideoAdminOut)


@admin_router.post("/{video_id}/complete", response_model=VideoAdminOut)
async def complete(
    video_id: str,
    session: AsyncSession = Depends(get_neo4j_session),
    admin: UserOut = Depends(require("videos.add")),
) -> VideoAdminOut:
    """Step 2: check both files; only then is the video shown. A rejected upload is removed."""
    row = await repo.get(session, video_id, ready_only=False)
    if row is None:
        raise _not_found()
    try:
        await guide_videos.verify_video(row["video_blob"])
        await guide_videos.verify_poster(row["poster_blob"])
    except guide_videos.VideoRejected as exc:
        await guide_videos.delete(row["video_blob"])
        await guide_videos.delete(row["poster_blob"])
        await repo.delete(session, video_id)
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    await repo.mark_ready(session, video_id)
    await activity.record(session, actor_id=admin.id, action="video.add", item_kind="video", item_id=video_id,
                          item_label=row["title"])
    return await _out(await repo.get(session, video_id), VideoAdminOut)


@admin_router.post("/{video_id}/poster", response_model=PosterUpload)
async def poster_upload(
    video_id: str,
    body: PosterReplaceIn,
    session: AsyncSession = Depends(get_neo4j_session),
    admin: UserOut = Depends(require("videos.remove")),
) -> PosterUpload:
    """A new preview image (under a new name, see guide_videos.poster_blob)."""
    if await repo.get(session, video_id) is None:
        raise _not_found()
    blob = guide_videos.poster_blob(video_id, _EXT[body.poster_type])
    return PosterUpload(poster_blob=blob, upload=_target(await guide_videos.upload_link(blob), body.poster_type))


@admin_router.post("/{video_id}/poster/complete", response_model=VideoAdminOut)
async def poster_complete(
    video_id: str,
    body: PosterCompleteIn,
    session: AsyncSession = Depends(get_neo4j_session),
    admin: UserOut = Depends(require("videos.remove")),
) -> VideoAdminOut:
    if not body.poster_blob.startswith(f"{video_id}-poster-") or await repo.get(session, video_id) is None:
        raise _not_found()
    try:
        await guide_videos.verify_poster(body.poster_blob)
    except guide_videos.VideoRejected as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    await guide_videos.delete(await repo.set_poster(session, video_id, body.poster_blob, admin.id))
    await activity.record(session, actor_id=admin.id, action="video.poster", item_kind="video", item_id=video_id)
    return await _out(await repo.get(session, video_id), VideoAdminOut)


@admin_router.delete("/{video_id}", status_code=204)
async def delete(
    video_id: str,
    session: AsyncSession = Depends(get_neo4j_session),
    admin: UserOut = Depends(require("videos.remove")),
) -> None:
    row = await repo.delete(session, video_id)
    if row is None:
        raise _not_found()
    await guide_videos.delete(row["video_blob"])
    await guide_videos.delete(row["poster_blob"])
    await activity.record(session, actor_id=admin.id, action="video.remove", item_kind="video", item_id=video_id,
                          item_label=row["title"])
