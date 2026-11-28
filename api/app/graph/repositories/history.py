"""A person's past live interviews. Every query is owner- and expiry-scoped:
an interview that is someone else's, expired or unfinished does not exist here."""
from __future__ import annotations

import json

from neo4j import AsyncSession

from app.graph.repositories.peer_feedback import DROP_PEER_FEEDBACK

# Shared filter: own, finished (has a transcript), not expired.
_VISIBLE = """
s.user_id = $user_id AND s.transcript_json IS NOT NULL
AND (s.expires_at IS NULL OR s.expires_at > datetime())
"""

_ITEM = """
s.id AS id, s.started_at AS started_at, s.duration_ms AS duration_ms, s.language AS language,
c.name AS company_name, r.title AS role_title, s.interviewer_name AS interviewer_name,
s.feedback_json IS NOT NULL AS has_report, s.recording_blob IS NOT NULL AS has_recording,
s.expires_at AS expires_at
"""


def _native(row: dict) -> dict:
    for key in ("started_at", "expires_at"):
        if row.get(key) is not None:
            row[key] = row[key].to_native()
    return row


async def list_for_user(session: AsyncSession, user_id: str) -> list[dict]:
    result = await session.run(
        f"""
        MATCH (s:Session) WHERE {_VISIBLE}
        OPTIONAL MATCH (s)-[:FOR]->(r:Role)<-[:HAS_ROLE]-(c:Company)
        RETURN {_ITEM} ORDER BY s.started_at DESC LIMIT 500""",
        user_id=user_id,
    )
    return [_native(r) for r in await result.data()]


async def get_for_user(session: AsyncSession, user_id: str, session_id: str) -> dict | None:
    result = await session.run(
        f"""
        MATCH (s:Session {{id: $session_id}}) WHERE {_VISIBLE}
        OPTIONAL MATCH (s)-[:FOR]->(r:Role)<-[:HAS_ROLE]-(c:Company)
        RETURN {_ITEM}, s.transcript_json AS transcript_json, s.feedback_json AS feedback_json,
               s.recording_blob AS recording_blob, s.recording_type AS recording_type""",
        user_id=user_id, session_id=session_id,
    )
    record = await result.single()
    if record is None:
        return None
    row = _native(record.data())
    row["transcript"] = json.loads(row.pop("transcript_json"))
    return row


async def delete_for_user(session: AsyncSession, user_id: str, session_id: str) -> tuple[bool, str | None]:
    """(deleted, recording blob to remove from storage). Feedback requests go with it."""
    result = await session.run(
        f"""
        MATCH (s:Session {{id: $session_id}}) WHERE {_VISIBLE}
        WITH s, s.recording_blob AS blob
        {DROP_PEER_FEEDBACK}
        DETACH DELETE s
        RETURN blob""",
        user_id=user_id, session_id=session_id,
    )
    record = await result.single()
    return (record is not None, record["blob"] if record else None)


async def set_recording(
    session: AsyncSession, user_id: str, session_id: str, *, blob: str, size: int, content_type: str
) -> bool:
    """Mark a verified upload as this interview's recording."""
    result = await session.run(
        f"""
        MATCH (s:Session {{id: $session_id}}) WHERE {_VISIBLE}
        SET s.recording_blob = $blob, s.recording_size = $size, s.recording_type = $content_type,
            s.recording_saved_at = datetime()
        RETURN s.id AS id""",
        user_id=user_id, session_id=session_id, blob=blob, size=size, content_type=content_type,
    )
    return await result.single() is not None


async def delete_all_for_user(session: AsyncSession, user_id: str) -> list[str]:
    """Every interview of the person (expired or not); returns their recordings to delete."""
    result = await session.run(
        f"""MATCH (s:Session {{user_id: $user_id}})
           WITH collect(s) AS sessions, [x IN collect(s.recording_blob) WHERE x IS NOT NULL] AS blobs
           CALL (sessions) {{
               UNWIND sessions AS s
               {DROP_PEER_FEEDBACK}
               DETACH DELETE s
           }}
           RETURN blobs""",
        user_id=user_id,
    )
    record = await result.single()
    return record["blobs"] if record else []
