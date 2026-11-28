"""Interview tip videos: everyone signed in watches, admins add and remove."""
from __future__ import annotations

import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from neo4j import AsyncSession

from app.auth import current_user, ensure, require_any
from app.graph.driver import get_neo4j_session
from app.graph.repositories import activity, ownership
from app.graph.repositories import videos as repo
from app.schemas.user import UserOut
from app.schemas.videos import (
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
# Each endpoint checks Add or Remove videos for the video's company (general
# videos need the permission for all companies).
admin_router = APIRouter(prefix="/admin/videos", tags=["videos"])
VIDEO_PERMISSIONS = ("videos.add", "videos.remove")


async def _company(session: AsyncSession, user: UserOut, permission: str, video_id: str) -> str | None:
    try:
        company = await ownership.company_of(session, "video", video_id)
    except ownership.NotFound:
        raise _not_found() from None
    ensure(user, permission, company)
    return company

_EXT = {"image/jpeg": "jpg", "image/png": "png"}


def _target(url: str, content_type: str) -> UploadTarget:
    return UploadTarget(url=url, headers={"x-ms-blob-type": "BlockBlob", "Content-Type": content_type})


async def _out(row: dict, model=VideoOut):
    return model(**row, poster_url=await guide_videos.poster_link(row["poster_blob"]))


def _not_found() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, "Video not found")


@router.get("", response_model=list[VideoOut])
async def list_videos(
    company: str | None = Query(None, max_length=100, description="Company videos; leave out for general ones"),
    session: AsyncSession = Depends(get_neo4j_session),
) -> list[VideoOut]:
    """Preview images and titles only: the video itself loads after Play."""
    return [await _out(row) for row in await repo.list_videos(session, company)]


@router.post("/{video_id}/play", response_model=PlayOut)
async def play(video_id: str, session: AsyncSession = Depends(get_neo4j_session)) -> PlayOut:
    row = await repo.get(session, video_id)
    if row is None:
        raise _not_found()
    return PlayOut(url=await guide_videos.play_link(row["video_blob"]))


# ---------- Admins ----------


@admin_router.get("", response_model=list[VideoAdminOut])
async def list_all(
    session: AsyncSession = Depends(get_neo4j_session), user: UserOut = Depends(require_any(*VIDEO_PERMISSIONS))
) -> list[VideoAdminOut]:
    allowed = user.companies(*VIDEO_PERMISSIONS)
    rows = [r for r in await repo.list_all(session) if allowed is None or r["company"] in allowed]
    return [await _out(row, VideoAdminOut) for row in rows]


@admin_router.post("", status_code=201, response_model=VideoCreated)
async def create(
    body: VideoCreateIn,
    session: AsyncSession = Depends(get_neo4j_session),
    admin: UserOut = Depends(current_user),
) -> VideoCreated:
    """Step 1: a hidden entry and two upload links (video and preview image)."""
    ensure(admin, "videos.add", body.company)
    video_id = str(uuid.uuid4())
    video_blob = guide_videos.video_blob(video_id)
    poster_blob = guide_videos.poster_blob(video_id, _EXT[body.poster_type])
    created = await repo.create_pending(
        session,
        video_id=video_id,
        company=body.company,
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
    if not created:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Company '{body.company}' not found")
    return VideoCreated(
        id=video_id,
        video=_target(await guide_videos.upload_link(video_blob), body.content_type),
        poster=_target(await guide_videos.upload_link(poster_blob), body.poster_type),
    )


@admin_router.post("/{video_id}/complete", response_model=VideoAdminOut)
async def complete(
    video_id: str, session: AsyncSession = Depends(get_neo4j_session), admin: UserOut = Depends(current_user)
) -> VideoAdminOut:
    """Step 2: check both files; only then is the video shown. A rejected upload is removed."""
    company = await _company(session, admin, "videos.add", video_id)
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
                          item_label=row["title"], company=company)
    return await _out(await repo.get(session, video_id), VideoAdminOut)


@admin_router.post("/{video_id}/poster", response_model=PosterUpload)
async def poster_upload(
    video_id: str,
    body: PosterReplaceIn,
    session: AsyncSession = Depends(get_neo4j_session),
    admin: UserOut = Depends(current_user),
) -> PosterUpload:
    """A new preview image (under a new name, see guide_videos.poster_blob)."""
    await _company(session, admin, "videos.remove", video_id)
    if await repo.get(session, video_id) is None:
        raise _not_found()
    blob = guide_videos.poster_blob(video_id, _EXT[body.poster_type])
    return PosterUpload(poster_blob=blob, upload=_target(await guide_videos.upload_link(blob), body.poster_type))


@admin_router.post("/{video_id}/poster/complete", response_model=VideoAdminOut)
async def poster_complete(
    video_id: str,
    body: PosterCompleteIn,
    session: AsyncSession = Depends(get_neo4j_session),
    admin: UserOut = Depends(current_user),
) -> VideoAdminOut:
    company = await _company(session, admin, "videos.remove", video_id)
    if not body.poster_blob.startswith(f"{video_id}-poster-") or await repo.get(session, video_id) is None:
        raise _not_found()
    try:
        await guide_videos.verify_poster(body.poster_blob)
    except guide_videos.VideoRejected as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    await guide_videos.delete(await repo.set_poster(session, video_id, body.poster_blob, admin.id))
    await activity.record(session, actor_id=admin.id, action="video.poster", item_kind="video", item_id=video_id,
                          company=company)
    return await _out(await repo.get(session, video_id), VideoAdminOut)


@admin_router.delete("/{video_id}", status_code=204)
async def delete(
    video_id: str, session: AsyncSession = Depends(get_neo4j_session), admin: UserOut = Depends(current_user)
) -> None:
    company = await _company(session, admin, "videos.remove", video_id)
    row = await repo.delete(session, video_id)
    if row is None:
        raise _not_found()
    await guide_videos.delete(row["video_blob"])
    await guide_videos.delete(row["poster_blob"])
    await activity.record(session, actor_id=admin.id, action="video.remove", item_kind="video", item_id=video_id,
                          item_label=row["title"], company=company)
