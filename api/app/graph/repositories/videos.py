"""Interview tip videos (Video nodes); the files are in Blob Storage."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from neo4j import AsyncSession

from app.graph import keys

_FIELDS = """
v.id AS id, v.title AS title, v.description AS description, c.name AS company,
v.duration_s AS duration_s, v.width AS width, v.height AS height,
v.poster_blob AS poster_blob, v.video_blob AS video_blob, v.size_bytes AS size_bytes,
v.created_at AS created_at, u.name AS uploaded_by
"""


def _native(row: dict) -> dict:
    """Neo4j's own date type becomes a Python datetime, which the API models expect."""
    if row.get("created_at") is not None and hasattr(row["created_at"], "to_native"):
        row["created_at"] = row["created_at"].to_native()
    return row


async def create_pending(session: AsyncSession, *, video_id: str, company: str | None, **props) -> bool:
    """A video that is not shown until its upload is confirmed. False if the company does not exist."""
    record = await (
        await session.run(
            """OPTIONAL MATCH (c:Company {name_key: $company_key})
               WITH c WHERE $company_key IS NULL OR c IS NOT NULL
               CREATE (v:Video {id: $id, status: 'pending', created_at: datetime()})
               SET v += $props
               FOREACH (_ IN CASE WHEN c IS NULL THEN [] ELSE [1] END | CREATE (v)-[:ABOUT]->(c))
               RETURN v.id AS id""",
            id=video_id,
            company_key=keys.normalize(company) if company else None,
            props=props,
        )
    ).single()
    return record is not None


async def get(session: AsyncSession, video_id: str, *, ready_only: bool = True) -> dict | None:
    record = await (
        await session.run(
            f"""MATCH (v:Video {{id: $id}}) WHERE NOT $ready_only OR v.status = 'ready'
                OPTIONAL MATCH (v)-[:ABOUT]->(c:Company)
                OPTIONAL MATCH (u:User {{id: v.uploaded_by}})
                RETURN {_FIELDS}, v.status AS status""",
            id=video_id, ready_only=ready_only,
        )
    ).single()
    return _native(record.data()) if record else None


async def mark_ready(session: AsyncSession, video_id: str) -> None:
    await session.run("MATCH (v:Video {id: $id}) SET v.status = 'ready', v.ready_at = datetime()", id=video_id)


async def list_videos(session: AsyncSession, company: str | None) -> list[dict]:
    """Ready videos of one company, or the general ones (company None), newest first."""
    result = await session.run(
        f"""MATCH (v:Video {{status: 'ready'}})
            OPTIONAL MATCH (v)-[:ABOUT]->(c:Company)
            WITH v, c WHERE ($company IS NULL AND c IS NULL) OR ($company IS NOT NULL AND c.name = $company)
            OPTIONAL MATCH (u:User {{id: v.uploaded_by}})
            RETURN {_FIELDS} ORDER BY v.created_at DESC""",
        company=company,
    )
    return [_native(row) for row in await result.data()]


async def list_all(session: AsyncSession) -> list[dict]:
    result = await session.run(
        f"""MATCH (v:Video {{status: 'ready'}})
            OPTIONAL MATCH (v)-[:ABOUT]->(c:Company)
            OPTIONAL MATCH (u:User {{id: v.uploaded_by}})
            RETURN {_FIELDS} ORDER BY company, v.created_at DESC"""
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
