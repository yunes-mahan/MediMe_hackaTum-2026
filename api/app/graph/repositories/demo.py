"""Demo data for presentations: marks, dates and removes it. Used only by scripts/demo_data.py."""
from __future__ import annotations

from neo4j import AsyncSession


async def date_call(session: AsyncSession, session_id: str, started_at: str, duration_ms: int) -> None:
    """Move a demo call to a moment in the past (for the trend) and mark it, its reviews and notifications."""
    await session.run(
        """MATCH (s:Session {id: $sid})
           SET s.demo = true, s.started_at = datetime($started), s.expires_at = null,
               s.ended_at = datetime($started) + duration({milliseconds: $ms}),
               s.graded_at = datetime($started) + duration({milliseconds: $ms + 60000})""",
        sid=session_id, started=started_at, ms=duration_ms,
    )


async def mark_user(session: AsyncSession, user_id: str) -> None:
    await session.run("MATCH (u:User {id: $id}) SET u.demo = true", id=user_id)


async def mark_shares(session: AsyncSession) -> None:
    """Reviews and notifications that belong to demo calls."""
    await session.run(
        """MATCH (s:Session {demo: true})
           OPTIONAL MATCH (s)-[:HAS_FEEDBACK_REQUEST]->(fr:FeedbackRequest)
           OPTIONAL MATCH (n:Notification {session_id: s.id})
           SET fr.demo = true, n.demo = true"""
    )


async def remove(session: AsyncSession) -> dict:
    """Delete every demo call, review, notification and account; keep 'done' only where a real call earned it."""
    record = await (
        await session.run(
            """OPTIONAL MATCH (s:Session {demo: true})
               WITH collect(DISTINCT s) AS calls, collect(DISTINCT s.user_id) AS owners
               CALL (calls) {
                   UNWIND calls AS s
                   OPTIONAL MATCH (s)-[:HAS_FEEDBACK_REQUEST]->(fr:FeedbackRequest)
                   OPTIONAL MATCH (n:Notification {session_id: s.id})
                   DETACH DELETE fr, n, s
               }
               WITH size(calls) AS removed_calls, owners
               OPTIONAL MATCH (u:User)-[r:COMPLETED]->(c:PatientCase) WHERE u.id IN owners
                 AND NOT EXISTS { MATCH (s:Session {case_id: c.id, user_id: u.id}) WHERE s.score >= 70 }
                 AND NOT coalesce(r.exam_passed, false)
               DELETE r
               WITH removed_calls
               OPTIONAL MATCH (u:User {demo: true})
               WITH removed_calls, collect(u) AS users
               FOREACH (u IN users | DETACH DELETE u)
               RETURN removed_calls, size(users) AS removed_users"""
        )
    ).single()
    return dict(record)
