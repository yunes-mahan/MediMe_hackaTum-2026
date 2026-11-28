"""Deletes patient calls past their keep time (with recordings, shares and
notifications), recordings and tip videos whose upload never finished, and
old notifications and log entries.

Runs at startup and every 6 hours while the API runs (or by hand:
scripts/cleanup_expired.py). Every applied run is logged in one line and
recorded for Admin → Maintenance.
"""
from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Literal
from uuid import uuid4

from neo4j import AsyncSession

from app.config import get_settings
from app.graph.driver import neo4j_driver
from app.graph.repositories import activity, maintenance, notifications, patient_session, practice_attempt
from app.graph.repositories import videos as videos_repo
from app.services import guide_videos, recordings

logger = logging.getLogger(__name__)

INTERVAL = timedelta(hours=6)
# A video upload that was never confirmed after this long is given up.
UNFINISHED_MIN_AGE = timedelta(hours=24)


@dataclass
class CleanupResult:
    expired_sessions: int = 0
    deleted_recordings: int = 0
    unfinished_uploads: int = 0
    old_notifications: int = 0

    def summary(self) -> str:
        if not (self.expired_sessions or self.unfinished_uploads or self.old_notifications):
            return "nothing to delete"
        return (
            f"deleted {self.expired_sessions} expired conversations ({self.deleted_recordings} recordings), "
            f"{self.unfinished_uploads} unfinished uploads, "
            f"{self.old_notifications} old notifications"
        )


async def delete_expired(session: AsyncSession, *, min_age: timedelta = UNFINISHED_MIN_AGE) -> CleanupResult:
    result = CleanupResult()
    for call in await patient_session.expired(session):
        # Recording first: if that fails, the call stays and is retried next run.
        if call["recording_name"]:
            await recordings.delete(call["recording_name"])
            result.deleted_recordings += 1
        await patient_session.delete_call(session, call["id"])
        result.expired_sessions += 1
    result.old_notifications = await notifications.delete_old(session)
    if old_attempts := await practice_attempt.delete_expired(session):
        logger.info("Cleanup: deleted %d practice answers past their keep time", old_attempts)
    if old_entries := await activity.delete_old(session):
        logger.info("Cleanup: deleted %d activity log entries older than %d days", old_entries, activity.KEEP_DAYS)
    for video in await videos_repo.stale_pending(session, min_age):
        # Files first: if that fails, the entry stays and is retried next run.
        await guide_videos.delete(video["video_blob"])
        await guide_videos.delete(video["poster_blob"])
        await videos_repo.delete(session, video["id"])
        result.unfinished_uploads += 1
    # Recordings uploaded but never confirmed (or whose call is gone).
    attached = await patient_session.recording_names(session)
    cutoff = datetime.now(timezone.utc) - min_age
    for name, modified in await recordings.list_all():
        if name not in attached and modified <= cutoff:
            await recordings.delete(name)
            result.unfinished_uploads += 1
    return result


async def run_and_record(session: AsyncSession, source: Literal["job", "api"]) -> CleanupResult:
    """Runs the cleanup, logs one line and stores the run (also when it fails, then re-raises)."""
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
                "deleted_recordings": result.deleted_recordings, "orphaned_recordings": result.unfinished_uploads,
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
            logger.warning("Cleanup failed; retrying at the next interval")
        await asyncio.sleep(INTERVAL.total_seconds())
