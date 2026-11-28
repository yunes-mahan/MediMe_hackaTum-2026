"""Deletes expired interviews (with their feedback requests), orphaned recordings
and notifications older than 90 days.

Expired interviews are already hidden from the history at read time, so this
only has to catch up; it runs at startup, every 6 hours while the API runs, and
nightly as scripts/cleanup_expired.py (Container Apps job). Every applied run is
logged in one line and recorded for Admin → Maintenance.
"""
from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Literal
from uuid import uuid4

from neo4j import AsyncSession

from app.config import get_settings
from app.graph.driver import neo4j_driver
from app.graph.repositories import activity, maintenance, peer_feedback
from app.graph.repositories.peer_feedback import DROP_PEER_FEEDBACK
from app.graph.repositories import videos as videos_repo
from app.services import guide_videos, recordings

logger = logging.getLogger(__name__)

INTERVAL = timedelta(hours=6)
# An upload that was never completed leaves a file without an interview.
ORPHAN_MIN_AGE = timedelta(hours=24)
_BATCH = 500


@dataclass
class CleanupResult:
    expired_sessions: int = 0
    deleted_recordings: list[str] = field(default_factory=list)
    orphaned_recordings: list[str] = field(default_factory=list)
    old_notifications: int = 0

    def summary(self) -> str:
        if not (self.expired_sessions or self.orphaned_recordings or self.old_notifications):
            return "nothing to delete"
        return (
            f"deleted {self.expired_sessions} expired interviews ({len(self.deleted_recordings)} recordings), "
            f"{len(self.orphaned_recordings)} orphaned recordings, {self.old_notifications} old notifications"
        )


async def delete_expired(
    session: AsyncSession, *, apply: bool = True, orphan_min_age: timedelta = ORPHAN_MIN_AGE
) -> CleanupResult:
    result = CleanupResult()
    rows = await (
        await session.run(
            """MATCH (s:Session) WHERE s.expires_at IS NOT NULL AND s.expires_at <= datetime()
               RETURN s.id AS id, s.recording_blob AS blob LIMIT $batch""",
            batch=_BATCH,
        )
    ).data()
    for row in rows:
        result.expired_sessions += 1
        if not apply:
            continue
        # Recording first: if that fails, the interview stays and is retried next run.
        if row["blob"]:
            await recordings.delete_recording(row["blob"])
            result.deleted_recordings.append(row["blob"])
        await session.run(f"MATCH (s:Session {{id: $id}}) {DROP_PEER_FEEDBACK} DETACH DELETE s", id=row["id"])

    if apply:
        result.old_notifications = await peer_feedback.delete_old_notifications(session)
        if old_entries := await activity.delete_old(session):
            logger.info("Cleanup: deleted %d activity log entries older than %d days", old_entries, activity.KEEP_DAYS)

    referenced = {
        r["blob"]
        for r in await (
            await session.run("MATCH (s:Session) WHERE s.recording_blob IS NOT NULL RETURN s.recording_blob AS blob")
        ).data()
    }
    cutoff = datetime.now(timezone.utc) - orphan_min_age
    for name, modified in await recordings.list_recordings():
        if name not in referenced and modified <= cutoff:
            result.orphaned_recordings.append(name)
            if apply:
                await recordings.delete_recording(name)

    # Tip videos whose upload was never confirmed: shown as unfinished uploads too.
    for video in await videos_repo.stale_pending(session, orphan_min_age):
        result.orphaned_recordings.append(video["video_blob"])
        if apply:
            # Files first: if that fails, the entry stays and is retried next run.
            await guide_videos.delete(video["video_blob"])
            await guide_videos.delete(video["poster_blob"])
            await videos_repo.delete(session, video["id"])
    return result


async def run_and_record(session: AsyncSession, source: Literal["job", "api"]) -> CleanupResult:
    """Applies the cleanup, logs one line and stores the run (also when it fails, then re-raises)."""
    started_at = datetime.now(timezone.utc)
    clock = time.monotonic()
    result, error = CleanupResult(), None
    try:
        result = await delete_expired(session)
    except Exception as err:
        error = f"{type(err).__name__}: {err}"[:500]
        raise
    finally:
        duration_ms = int((time.monotonic() - clock) * 1000)
        if error:
            logger.error("Cleanup (%s) failed after %.1f s: %s", source, duration_ms / 1000, error)
        else:
            logger.info("Cleanup (%s): %s (%.1f s)", source, result.summary(), duration_ms / 1000)
        try:
            await maintenance.record_cleanup_run(session, {
                "id": str(uuid4()), "source": source, "started_at": started_at, "duration_ms": duration_ms,
                "status": "failed" if error else "ok", "expired_sessions": result.expired_sessions,
                "deleted_recordings": len(result.deleted_recordings),
                "orphaned_recordings": len(result.orphaned_recordings),
                "old_notifications": result.old_notifications, "error": error,
            })
        except Exception:
            # Recording is for the dashboard only; never hide the cleanup's own outcome.
            logger.exception("Could not record the cleanup run")
    return result


async def run_periodically() -> None:
    """Background task for the API process: now, then every 6 hours."""
    while True:
        try:
            async with neo4j_driver.session(get_settings().neo4j_database) as session:
                await run_and_record(session, "api")
        except Exception:
            logger.warning("History cleanup failed; retrying at the next interval")
        await asyncio.sleep(INTERVAL.total_seconds())
