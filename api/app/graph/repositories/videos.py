"""Tip videos (Video nodes); the files are in local file storage."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from neo4j import AsyncSession

_FIELDS = """
v.id AS id, v.title AS title, v.description AS description, coalesce(v.source, 'upload') AS source,
v.youtube_id AS youtube_id, coalesce(v.featured, false) AS featured,
v.duration_s AS duration_s, v.width AS width, v.height AS height,
v.poster_blob AS poster_blob, v.video_blob AS video_blob, v.size_bytes AS size_bytes,
v.created_at AS created_at, u.name AS uploaded_by
"""


def _native(row: dict) -> dict:
    """Neo4j's own date type becomes a Python datetime, which the API models expect."""
    if row.get("created_at") is not None and hasattr(row["created_at"], "to_native"):
        row["created_at"] = row["created_at"].to_native()
    return row


async def create_pending(session: AsyncSession, *, video_id: str, **props) -> None:
    """A video that is not shown until its upload is confirmed."""
    await session.run(
        "CREATE (v:Video {id: $id, status: 'pending', created_at: datetime()}) SET v += $props",
        id=video_id, props=props,
    )


async def get(session: AsyncSession, video_id: str, *, ready_only: bool = True) -> dict | None:
    record = await (
        await session.run(
            f"""MATCH (v:Video {{id: $id}}) WHERE NOT $ready_only OR v.status = 'ready'
                OPTIONAL MATCH (u:User {{id: v.uploaded_by}})
                RETURN {_FIELDS}, v.status AS status""",
            id=video_id, ready_only=ready_only,
        )
    ).single()
    return _native(record.data()) if record else None


async def create_youtube(session: AsyncSession, *, video_id: str, **props) -> None:
    """A YouTube video is ready at once: nothing to upload or check."""
    await session.run(
        """CREATE (v:Video {id: $id, status: 'ready', source: 'youtube', created_at: datetime(), ready_at: datetime(),
                            duration_s: 0, width: 16, height: 9})
           SET v += $props""",
        id=video_id, props=props,
    )


async def set_featured(session: AsyncSession, video_id: str, featured: bool) -> bool:
    """One video at most is featured (Start here on the home page)."""
    record = await (
        await session.run(
            """MATCH (v:Video {id: $id, status: 'ready'})
               CALL (v) {
                   MATCH (other:Video) WHERE other.featured AND other <> v
                   SET other.featured = false
               }
               SET v.featured = $featured
               RETURN v.id AS id""",
            id=video_id, featured=featured,
        )
    ).single()
    return record is not None


async def ensure_youtube_seed(session: AsyncSession, *, video_id: str, youtube_id: str, title: str,
                              description: str | None) -> bool:
    """Setup: add the example YouTube video once (featured if nothing else is). True if created."""
    record = await (
        await session.run(
            """OPTIONAL MATCH (f:Video {featured: true})
               WITH count(f) AS featured
               MERGE (v:Video {id: $id})
               ON CREATE SET v.status = 'ready', v.source = 'youtube', v.youtube_id = $yt, v.title = $title,
                             v.description = $description, v.duration_s = 0, v.width = 16, v.height = 9,
                             v.created_at = datetime(), v.ready_at = datetime(), v.featured = (featured = 0),
                             v._new = true
               WITH v, coalesce(v._new, false) AS created
               REMOVE v._new
               RETURN created""",
            id=video_id, yt=youtube_id, title=title, description=description,
        )
    ).single()
    return bool(record and record["created"])


async def mark_ready(session: AsyncSession, video_id: str) -> None:
    await session.run("MATCH (v:Video {id: $id}) SET v.status = 'ready', v.ready_at = datetime()", id=video_id)


async def list_videos(session: AsyncSession) -> list[dict]:
    """Ready videos, newest first."""
    result = await session.run(
        f"""MATCH (v:Video {{status: 'ready'}})
            OPTIONAL MATCH (u:User {{id: v.uploaded_by}})
            RETURN {_FIELDS} ORDER BY v.created_at DESC"""
    )
    return [_native(row) for row in await result.data()]


async def set_poster(session: AsyncSession, video_id: str, poster_blob: str, admin_id: str) -> str | None:
    """New preview; returns the old preview's blob name (to delete)."""
    record = await (
        await session.run(
            """MATCH (v:Video {id: $id})
               WITH v, v.poster_blob AS old
               SET v.poster_blob = $blob, v.updated_by = $admin, v.updated_at = datetime()
               RETURN old""",
            id=video_id, blob=poster_blob, admin=admin_id,
        )
    ).single()
    return record["old"] if record else None


async def delete(session: AsyncSession, video_id: str) -> dict | None:
    """Removes the entry; returns its blob names (for deleting the files) and title."""
    record = await (
        await session.run(
            """MATCH (v:Video {id: $id})
               WITH v, v.title AS title, v.video_blob AS video_blob, v.poster_blob AS poster_blob
               DETACH DELETE v
               RETURN title, video_blob, poster_blob""",
            id=video_id,
        )
    ).single()
    return record.data() if record else None


async def stale_pending(session: AsyncSession, older_than: timedelta = timedelta(hours=24)) -> list[dict]:
    """Uploads that were never confirmed (page closed, failed check)."""
    cutoff = datetime.now(timezone.utc) - older_than
    result = await session.run(
        """MATCH (v:Video {status: 'pending'}) WHERE v.created_at < datetime($cutoff)
           RETURN v.id AS id, v.video_blob AS video_blob, v.poster_blob AS poster_blob""",
        cutoff=cutoff.isoformat(),
    )
    return await result.data()
