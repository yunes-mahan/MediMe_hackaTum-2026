"""Feedback requests on live interviews, colleague search and in-app notifications.

A FeedbackRequest hangs off the Session it is about, so it is deleted with it.
A colleague sees an interview only through their own open or answered request.
"""
from __future__ import annotations

from uuid import uuid4

from neo4j import AsyncSession

from app.schemas.peer_feedback import MAX_REQUESTS_PER_INTERVIEW

# For deleting an interview: put inside a query where `s` is the Session.
DROP_PEER_FEEDBACK = """
CALL (s) {
    OPTIONAL MATCH (s)-[:HAS_FEEDBACK_REQUEST]->(fr:FeedbackRequest)
    DETACH DELETE fr
}
CALL (s) {
    OPTIONAL MATCH (n:Notification {session_id: s.id})
    DETACH DELETE n
}
"""

# A finished interview that has not expired (owner or colleague view).
_ALIVE = "s.transcript_json IS NOT NULL AND (s.expires_at IS NULL OR s.expires_at > datetime())"
_GRANTS_ACCESS = "fr.status IN ['open', 'answered']"
NOTIFICATION_KEEP_DAYS = 90


class NotFound(Exception):
    pass


class Refused(Exception):
    """The request breaks a rule; the message is shown to the person."""


def _native(row: dict, *keys: str) -> dict:
    for key in keys:
        if row.get(key) is not None:
            row[key] = row[key].to_native()
    return row


_REQUEST_DATES = ("created_at", "answered_at", "edited_at")


# ---------- Colleague search ----------

async def search_people(session: AsyncSession, me: str, query: str, limit: int = 10) -> list[dict]:
    """Active accounts only (signed in at least once), never the caller."""
    result = await session.run(
        """MATCH (u:User) WHERE u.status = 'active' AND u.id <> $me
             AND (toLower(u.name) CONTAINS $q OR u.email CONTAINS $q)
           RETURN u.id AS id, u.name AS name, u.email AS email ORDER BY u.name LIMIT $limit""",
        me=me, q=query.strip().lower(), limit=limit,
    )
    return await result.data()


# ---------- Owner ----------

async def create_request(session: AsyncSession, owner: str, session_id: str, reviewer_id: str) -> dict:
    """Ask a colleague; run inside a write transaction. Raises NotFound or Refused."""
    # Writing to the interview first locks it, so two quick clicks cannot both pass the checks.
    check = await (
        await session.run(
            f"""MATCH (s:Session {{id: $sid}}) WHERE s.user_id = $owner AND {_ALIVE}
                SET s.feedback_requests_changed_at = datetime()
                WITH s
                OPTIONAL MATCH (rv:User {{id: $rid}})
                OPTIONAL MATCH (s)-[:HAS_FEEDBACK_REQUEST]->(fr:FeedbackRequest) WHERE {_GRANTS_ACCESS}
                RETURN rv.status AS status, rv.name AS name, count(fr) AS active,
                       sum(CASE WHEN fr.reviewer_id = $rid THEN 1 ELSE 0 END) AS already""",
            sid=session_id, owner=owner, rid=reviewer_id,
        )
    ).single()
    if check is None:
        raise NotFound()
    if reviewer_id == owner or check["status"] != "active":
        raise Refused("This colleague cannot be asked.")
    if check["already"]:
        raise Refused(f"{check['name']} has already been asked.")
    if check["active"] >= MAX_REQUESTS_PER_INTERVIEW:
        raise Refused(f"You can ask at most {MAX_REQUESTS_PER_INTERVIEW} colleagues per interview.")
    row = await (
        await session.run(
            """MATCH (s:Session {id: $sid})
               CREATE (s)-[:HAS_FEEDBACK_REQUEST]->(fr:FeedbackRequest {
                   id: $id, requester_id: $owner, reviewer_id: $rid, status: 'open', created_at: datetime()})
               CREATE (:Notification {id: $nid, user_id: $rid, kind: 'asked', request_id: $id,
                       session_id: $sid, actor_id: $owner, created_at: datetime()})
               RETURN fr.id AS id, fr.reviewer_id AS reviewer_id, $name AS reviewer_name, fr.status AS status,
                      fr.created_at AS created_at""",
            sid=session_id, id=str(uuid4()), nid=str(uuid4()), owner=owner, rid=reviewer_id, name=check["name"],
        )
    ).single()
    return _native(row.data(), *_REQUEST_DATES)


async def list_for_interview(session: AsyncSession, owner: str, session_id: str) -> list[dict] | None:
    """None when the interview is not the owner's (or gone)."""
    rows = await (
        await session.run(
            f"""MATCH (s:Session {{id: $sid}}) WHERE s.user_id = $owner AND {_ALIVE}
                OPTIONAL MATCH (s)-[:HAS_FEEDBACK_REQUEST]->(fr:FeedbackRequest)
                OPTIONAL MATCH (rv:User {{id: fr.reviewer_id}})
                RETURN fr.id AS id, fr.reviewer_id AS reviewer_id, rv.name AS reviewer_name, fr.status AS status,
                       fr.rating AS rating, fr.feedback AS feedback, fr.created_at AS created_at, fr.answered_at AS answered_at,
                       fr.edited_at AS edited_at
                ORDER BY fr.created_at""",
            sid=session_id, owner=owner,
        )
    ).data()
    if not rows:
        return None
    return [_native(r, *_REQUEST_DATES) for r in rows if r["id"] is not None]


async def withdraw(session: AsyncSession, owner: str, session_id: str, request_id: str) -> bool:
    """Ends the colleague's access; their feedback (if any) is deleted with the request."""
    record = await (
        await session.run(
            f"""MATCH (s:Session {{id: $sid}})-[:HAS_FEEDBACK_REQUEST]->(fr:FeedbackRequest {{id: $rid}})
                WHERE s.user_id = $owner AND {_ALIVE}
                OPTIONAL MATCH (n:Notification {{request_id: fr.id}})
                WITH fr, collect(n) AS ns
                FOREACH (n IN ns | DELETE n)
                DETACH DELETE fr
                RETURN 1 AS done""",
            sid=session_id, rid=request_id, owner=owner,
        )
    ).single()
    return record is not None


# ---------- Asked colleague ----------

async def list_received(session: AsyncSession, me: str) -> list[dict]:
    rows = await (
        await session.run(
            f"""MATCH (s:Session)-[:HAS_FEEDBACK_REQUEST]->(fr:FeedbackRequest {{reviewer_id: $me}})
                WHERE {_GRANTS_ACCESS} AND {_ALIVE}
                OPTIONAL MATCH (s)-[:FOR]->(r:Role)<-[:HAS_ROLE]-(c:Company)
                OPTIONAL MATCH (o:User {{id: s.user_id}})
                RETURN s.id AS session_id, o.name AS owner_name, c.name AS company_name, r.title AS role_title,
                       s.started_at AS started_at,
                       fr {{.id, .status, .rating, .feedback, .created_at, .answered_at, .edited_at}} AS request
                ORDER BY fr.status = 'open' DESC, fr.created_at DESC LIMIT 200""",
            me=me,
        )
    ).data()
    for r in rows:
        _native(r, "started_at")
        _native(r["request"], *_REQUEST_DATES)
    return rows


async def my_request(session: AsyncSession, me: str, session_id: str) -> dict | None:
    """The colleague's request that gives access to this interview, with the owner's name."""
    record = await (
        await session.run(
            f"""MATCH (s:Session {{id: $sid}})-[:HAS_FEEDBACK_REQUEST]->(fr:FeedbackRequest {{reviewer_id: $me}})
                WHERE {_GRANTS_ACCESS} AND {_ALIVE}
                OPTIONAL MATCH (o:User {{id: s.user_id}})
                RETURN s.user_id AS owner_id, o.name AS owner_name,
                       fr {{.id, .status, .rating, .feedback, .created_at, .answered_at, .edited_at}} AS request""",
            sid=session_id, me=me,
        )
    ).single()
    if record is None:
        return None
    row = record.data()
    _native(row["request"], *_REQUEST_DATES)
    return row


async def answer(session: AsyncSession, me: str, session_id: str, rating: int, feedback: str) -> dict:
    """Write or edit the stars and feedback. The owner is notified the first time only."""
    record = await (
        await session.run(
            f"""MATCH (s:Session {{id: $sid}})-[:HAS_FEEDBACK_REQUEST]->(fr:FeedbackRequest {{reviewer_id: $me}})
                WHERE {_GRANTS_ACCESS} AND {_ALIVE}
                WITH s, fr, fr.status = 'open' AS first
                SET fr.rating = $rating,
                    fr.feedback = $feedback,
                    fr.status = 'answered',
                    fr.answered_at = CASE WHEN first THEN datetime() ELSE fr.answered_at END,
                    fr.edited_at = CASE WHEN first THEN fr.edited_at ELSE datetime() END
                FOREACH (_ IN CASE WHEN first THEN [1] ELSE [] END |
                    CREATE (:Notification {{id: $nid, user_id: s.user_id, kind: 'answered', request_id: fr.id,
                            session_id: s.id, actor_id: $me, created_at: datetime()}}))
                RETURN fr {{.id, .status, .rating, .feedback, .created_at, .answered_at, .edited_at}} AS request""",
            sid=session_id, me=me, rating=rating, feedback=feedback, nid=str(uuid4()),
        )
    ).single()
    if record is None:
        raise NotFound()
    return _native(record["request"], *_REQUEST_DATES)


async def decline(session: AsyncSession, me: str, session_id: str) -> None:
    """Only an open request can be declined; access ends with it."""
    record = await (
        await session.run(
            f"""MATCH (s:Session {{id: $sid}})-[:HAS_FEEDBACK_REQUEST]->(fr:FeedbackRequest {{reviewer_id: $me}})
                WHERE {_GRANTS_ACCESS} AND {_ALIVE}
                RETURN fr.status AS status""",
            sid=session_id, me=me,
        )
    ).single()
    if record is None:
        raise NotFound()
    if record["status"] != "open":
        raise Refused("You have already given feedback on this interview.")
    await session.run(
        """MATCH (s:Session {id: $sid})-[:HAS_FEEDBACK_REQUEST]->(fr:FeedbackRequest {reviewer_id: $me, status: 'open'})
           SET fr.status = 'declined', fr.declined_at = datetime()
           WITH s, fr
           // The "you were asked" notice would only lead to a closed interview now.
           OPTIONAL MATCH (asked:Notification {request_id: fr.id, user_id: $me})
           DELETE asked
           CREATE (:Notification {id: $nid, user_id: s.user_id, kind: 'declined', request_id: fr.id,
                   session_id: s.id, actor_id: $me, created_at: datetime()})""",
        sid=session_id, me=me, nid=str(uuid4()),
    )


# ---------- Notifications ----------

async def notifications(session: AsyncSession, me: str, limit: int = 30) -> list[dict]:
    rows = await (
        await session.run(
            """MATCH (n:Notification {user_id: $me})
               OPTIONAL MATCH (a:User {id: n.actor_id})
               OPTIONAL MATCH (s:Session {id: n.session_id})-[:FOR]->(r:Role)<-[:HAS_ROLE]-(c:Company)
               OPTIONAL MATCH (fr:FeedbackRequest {id: n.request_id}) WHERE n.kind = 'answered'
               RETURN n.id AS id, n.kind AS kind, n.session_id AS session_id, a.name AS actor_name,
                      c.name AS company_name, r.title AS role_title, fr.rating AS rating, n.created_at AS created_at,
                      n.read_at IS NOT NULL AS read
               ORDER BY n.created_at DESC LIMIT $limit""",
            me=me, limit=limit,
        )
    ).data()
    return [_native(r, "created_at") for r in rows]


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


# ---------- Clean-up ----------

async def remove_reviewer(session: AsyncSession, user_id: str) -> None:
    """Account removed: open requests and their notifications go; given feedback stays (nameless)."""
    await session.run(
        """OPTIONAL MATCH (fr:FeedbackRequest {reviewer_id: $id, status: 'open'})
           OPTIONAL MATCH (n:Notification) WHERE n.request_id = fr.id
           DETACH DELETE n, fr""",
        id=user_id,
    )
    await session.run("MATCH (n:Notification {user_id: $id}) DELETE n", id=user_id)


async def delete_old_notifications(session: AsyncSession) -> int:
    record = await (
        await session.run(
            """MATCH (n:Notification) WHERE n.created_at < datetime() - duration({days: $days})
               WITH n LIMIT 5000 DELETE n RETURN count(*) AS deleted""",
            days=NOTIFICATION_KEEP_DAYS,
        )
    ).single()
    return record["deleted"] if record else 0
