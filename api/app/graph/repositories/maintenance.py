"""Records of cleanup runs, for Admin → Maintenance. Kept 90 days."""
from __future__ import annotations

from datetime import datetime

from neo4j import AsyncSession

KEEP_DAYS = 90


async def record_cleanup_run(session: AsyncSession, run: dict) -> None:
    """Stores one run and drops records older than KEEP_DAYS."""
    await session.run(
        """CREATE (:CleanupRun {id: $id, source: $source, started_at: $started_at, duration_ms: $duration_ms,
                   status: $status, expired_sessions: $expired_sessions, deleted_recordings: $deleted_recordings,
                   orphaned_recordings: $orphaned_recordings, old_notifications: $old_notifications, error: $error})
           WITH 1 AS done
           MATCH (old:CleanupRun) WHERE old.started_at < datetime() - duration({days: $keep})
           DELETE old""",
        **run, keep=KEEP_DAYS,
    )


async def cleanup_runs(session: AsyncSession, limit: int = 30) -> tuple[list[dict], datetime | None]:
    """Newest runs first, and when the last successful one started."""
    rows = await (
        await session.run(
            "MATCH (r:CleanupRun) RETURN r {.*} AS run ORDER BY r.started_at DESC LIMIT $limit", limit=limit
        )
    ).data()
    last = await (
        await session.run("MATCH (r:CleanupRun {status: 'ok'}) RETURN max(r.started_at) AS last")
    ).single()
    runs = [{**r["run"], "started_at": r["run"]["started_at"].to_native()} for r in rows]
    return runs, last["last"].to_native() if last and last["last"] else None
