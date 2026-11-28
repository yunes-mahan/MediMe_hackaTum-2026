"""In-app notifications ("shared with you", "reviewed", "declined") and their clean-up.

A notification points to a patient call (session_id) and the FeedbackRequest it
is about (request_id). Shares themselves live in patient_share.py.
"""
from __future__ import annotations

from neo4j import AsyncSession

KEEP_DAYS = 90

# For deleting a call: put inside a query where `s` is the Session.
DROP_SHARES = """
CALL (s) {
    OPTIONAL MATCH (s)-[:HAS_FEEDBACK_REQUEST]->(fr:FeedbackRequest)
    DETACH DELETE fr
}
CALL (s) {
    OPTIONAL MATCH (n:Notification {session_id: s.id})
    DETACH DELETE n
}
"""


async def notifications(session: AsyncSession, me: str, limit: int = 30) -> list[dict]:
    rows = await (
        await session.run(
            """MATCH (n:Notification {user_id: $me})
               OPTIONAL MATCH (a:User {id: n.actor_id})
               OPTIONAL MATCH (:Session {id: n.session_id})-[:WITH_CASE]->(c:PatientCase)
               OPTIONAL MATCH (fr:FeedbackRequest {id: n.request_id})
               RETURN n.id AS id, n.kind AS kind, n.session_id AS session_id, a.name AS actor_name,
                      c.title AS case_title,
                      CASE WHEN n.kind = 'answered' THEN fr.rating END AS rating,
                      CASE WHEN n.kind = 'answered' THEN fr.exam_score END AS exam_score,
                      n.created_at AS created_at, n.read_at IS NOT NULL AS read
               ORDER BY n.created_at DESC LIMIT $limit""",
            me=me, limit=limit,
        )
    ).data()
    for row in rows:
        row["created_at"] = row["created_at"].to_native()
    return rows


async def unread_count(session: AsyncSession, me: str) -> int:
    record = await (
        await session.run(
            "MATCH (n:Notification {user_id: $me}) WHERE n.read_at IS NULL RETURN count(n) AS unread", me=me
        )
    ).single()
    return record["unread"]


async def mark_read(session: AsyncSession, me: str, notification_id: str | None = None) -> None:
    """One notification, or all of the person's when no id is given."""
    await session.run(
        """MATCH (n:Notification {user_id: $me}) WHERE n.read_at IS NULL AND ($id IS NULL OR n.id = $id)
           SET n.read_at = datetime()""",
        me=me, id=notification_id,
    )


async def remove_reviewer(session: AsyncSession, user_id: str) -> None:
    """Account removed: open requests to them and their notifications go; given reviews stay (nameless)."""
    await session.run(
        """OPTIONAL MATCH (fr:FeedbackRequest {reviewer_id: $id, status: 'open'})
           OPTIONAL MATCH (n:Notification) WHERE n.request_id = fr.id
           DETACH DELETE n, fr""",
        id=user_id,
    )
    await session.run("MATCH (n:Notification {user_id: $id}) DELETE n", id=user_id)


async def delete_old(session: AsyncSession) -> int:
    record = await (
        await session.run(
            """MATCH (n:Notification) WHERE n.created_at < datetime() - duration({days: $days})
               WITH n LIMIT 5000 DELETE n RETURN count(*) AS deleted""",
            days=KEEP_DAYS,
        )
    ).single()
    return record["deleted"] if record else 0
