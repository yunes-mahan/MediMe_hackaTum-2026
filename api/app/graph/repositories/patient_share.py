"""Share a patient conversation with a tutor, for feedback or as an exam.

Uses the same FeedbackRequest and Notification nodes as peer feedback, with a
purpose ('feedback' or 'exam'). Only tutors and admins can be asked. An exam
score of the pass mark or more marks the case as done, like a graded call.
"""
from __future__ import annotations

from typing import Literal
from uuid import uuid4

from neo4j import AsyncSession

Purpose = Literal["feedback", "exam"]
MAX_SHARES = 3
_ALIVE = "s.transcript_json IS NOT NULL AND (s.expires_at IS NULL OR s.expires_at > datetime())"
_ACCESS = "fr.status IN ['open', 'answered']"
_REQUEST = "fr {.id, .status, .purpose, .rating, .exam_score, .feedback, .created_at, .answered_at, .reviewer_id}"


class NotFound(LookupError):
    pass


class Refused(ValueError):
    """The message is safe to show."""


def _native(row: dict | None) -> dict | None:
    if row is None:
        return None
    for key in ("created_at", "answered_at", "started_at"):
        if row.get(key) is not None and hasattr(row[key], "to_native"):
            row[key] = row[key].to_native()
    return row


async def search_tutors(session: AsyncSession, me: str, query: str, limit: int = 10) -> list[dict]:
    result = await session.run(
        """MATCH (u:User) WHERE u.status = 'active' AND u.id <> $me AND u.role IN ['tutor', 'admin']
             AND ($q = '' OR toLower(u.name) CONTAINS $q OR u.email CONTAINS $q)
           RETURN u.id AS id, u.name AS name, u.email AS email, u.role AS role ORDER BY u.name LIMIT $limit""",
        me=me, q=query.strip().lower(), limit=limit,
    )
    return await result.data()


async def share(session: AsyncSession, *, owner: str, session_id: str, reviewer_id: str, purpose: Purpose) -> dict:
    async def write(tx):
        check = await (
            await tx.run(
                f"""MATCH (s:Session {{id: $sid, kind: 'patient'}}) WHERE s.user_id = $owner AND {_ALIVE}
                    SET s.shares_changed_at = datetime()
                    WITH s
                    OPTIONAL MATCH (rv:User {{id: $rid}})
                    OPTIONAL MATCH (s)-[:HAS_FEEDBACK_REQUEST]->(fr:FeedbackRequest) WHERE {_ACCESS}
                    RETURN rv.status AS status, rv.role AS role, rv.name AS name, count(fr) AS active,
                           sum(CASE WHEN fr.reviewer_id = $rid THEN 1 ELSE 0 END) AS already,
                           sum(CASE WHEN fr.purpose = 'exam' THEN 1 ELSE 0 END) AS exams""",
                sid=session_id, owner=owner, rid=reviewer_id,
            )
        ).single()
        if check is None:
            raise NotFound()
        if reviewer_id == owner or check["status"] != "active" or check["role"] not in ("tutor", "admin"):
            raise Refused("Only tutors can be asked.")
        if check["already"]:
            raise Refused(f"{check['name']} has already been asked.")
        if check["active"] >= MAX_SHARES:
            raise Refused(f"You can share a conversation with at most {MAX_SHARES} tutors.")
        if purpose == "exam" and check["exams"]:
            raise Refused("This conversation is already shared as an exam.")
        row = await (
            await tx.run(
                f"""MATCH (s:Session {{id: $sid}})
                    CREATE (s)-[:HAS_FEEDBACK_REQUEST]->(fr:FeedbackRequest {{
                        id: $id, requester_id: $owner, reviewer_id: $rid, status: 'open', purpose: $purpose,
                        created_at: datetime()}})
                    CREATE (:Notification {{id: $nid, user_id: $rid, kind: 'asked', request_id: $id,
                            session_id: $sid, actor_id: $owner, created_at: datetime()}})
                    RETURN {_REQUEST} AS request""",
                sid=session_id, id=str(uuid4()), nid=str(uuid4()), owner=owner, rid=reviewer_id, purpose=purpose,
            )
        ).single()
        return {**_native(row["request"]), "reviewer_name": check["name"]}

    return await session.execute_write(write)


async def list_shares(session: AsyncSession, *, owner: str, session_id: str) -> list[dict] | None:
    rows = await (
        await session.run(
            f"""MATCH (s:Session {{id: $sid, kind: 'patient'}}) WHERE s.user_id = $owner
                OPTIONAL MATCH (s)-[:HAS_FEEDBACK_REQUEST]->(fr:FeedbackRequest)
                OPTIONAL MATCH (rv:User {{id: fr.reviewer_id}})
                RETURN CASE WHEN fr IS NULL THEN null ELSE {_REQUEST} END AS request, rv.name AS reviewer_name
                ORDER BY fr.created_at""",
            sid=session_id, owner=owner,
        )
    ).data()
    if not rows:
        return None
    return [{**_native(r["request"]), "reviewer_name": r["reviewer_name"]} for r in rows if r["request"]]


async def withdraw(session: AsyncSession, *, owner: str, session_id: str, request_id: str) -> bool:
    """Only open requests; an answered review stays."""
    record = await (
        await session.run(
            """MATCH (s:Session {id: $sid, kind: 'patient'})-[:HAS_FEEDBACK_REQUEST]->(fr:FeedbackRequest {id: $rid})
               WHERE s.user_id = $owner AND fr.status = 'open'
               SET fr.status = 'withdrawn'
               WITH fr
               OPTIONAL MATCH (n:Notification {request_id: fr.id, kind: 'asked'})
               DETACH DELETE n
               RETURN count(*) AS n""",
            sid=session_id, owner=owner, rid=request_id,
        )
    ).single()
    return bool(record and record["n"])


async def list_reviews(session: AsyncSession, me: str) -> list[dict]:
    """Conversations shared with this tutor, open ones first."""
    rows = await (
        await session.run(
            f"""MATCH (s:Session {{kind: 'patient'}})-[:HAS_FEEDBACK_REQUEST]->(fr:FeedbackRequest {{reviewer_id: $me}})
                WHERE {_ACCESS} AND {_ALIVE}
                MATCH (s)-[:WITH_CASE]->(c:PatientCase)
                OPTIONAL MATCH (o:User {{id: s.user_id}})
                RETURN s.id AS session_id, o.name AS student_name, c.id AS case_id, c.title AS case_title,
                       c.patient_name AS patient_name, s.started_at AS started_at,
                       s.score AS ai_score, {_REQUEST} AS request
                ORDER BY fr.status = 'open' DESC, fr.created_at DESC LIMIT 200""",
            me=me,
        )
    ).data()
    for row in rows:
        _native(row)
        _native(row["request"])
    return rows


async def review(session: AsyncSession, me: str, session_id: str) -> dict | None:
    """What the tutor needs: the call, its case and the request that gives access."""
    record = await (
        await session.run(
            f"""MATCH (s:Session {{id: $sid, kind: 'patient'}})-[:HAS_FEEDBACK_REQUEST]->(fr:FeedbackRequest {{reviewer_id: $me}})
                WHERE {_ACCESS} AND {_ALIVE}
                OPTIONAL MATCH (o:User {{id: s.user_id}})
                RETURN s.case_id AS case_id, s.language AS language, s.started_at AS started_at,
                       s.transcript_json AS transcript_json, s.feedback_json AS feedback_json,
                       s.recording_name AS recording_name, s.recording_type AS recording_type,
                       o.name AS student_name, {_REQUEST} AS request""",
            sid=session_id, me=me,
        )
    ).single()
    if record is None:
        return None
    row = _native(record.data())
    _native(row["request"])
    return row


async def answer(
    session: AsyncSession, *, me: str, session_id: str, rating: int | None, exam_score: int | None,
    feedback: str, pass_score: int,
) -> dict:
    """Write or edit the review. An exam score at the pass mark or more marks the case as done."""
    record = await (
        await session.run(
            f"""MATCH (s:Session {{id: $sid, kind: 'patient'}})-[:HAS_FEEDBACK_REQUEST]->(fr:FeedbackRequest {{reviewer_id: $me}})
                WHERE {_ACCESS} AND {_ALIVE}
                WITH s, fr, fr.status = 'open' AS first
                SET fr.rating = $rating, fr.exam_score = $exam_score, fr.feedback = $feedback, fr.status = 'answered',
                    fr.answered_at = CASE WHEN first THEN datetime() ELSE fr.answered_at END,
                    fr.edited_at = CASE WHEN first THEN fr.edited_at ELSE datetime() END
                FOREACH (_ IN CASE WHEN first THEN [1] ELSE [] END |
                    CREATE (:Notification {{id: $nid, user_id: s.user_id, kind: 'answered', request_id: fr.id,
                            session_id: s.id, actor_id: $me, created_at: datetime()}}))
                WITH s, fr
                OPTIONAL MATCH (u:User {{id: s.user_id}}), (c:PatientCase {{id: s.case_id}})
                FOREACH (_ IN CASE WHEN fr.purpose = 'exam' AND $exam_score >= $pass_score AND c IS NOT NULL
                                   THEN [1] ELSE [] END |
                    MERGE (u)-[r:COMPLETED]->(c)
                    ON CREATE SET r.best_score = $exam_score, r.first_at = datetime()
                    SET r.best_score = CASE WHEN $exam_score > r.best_score THEN $exam_score ELSE r.best_score END,
                        r.last_at = datetime(), r.exam_passed = true)
                RETURN {_REQUEST} AS request""",
            sid=session_id, me=me, rating=rating, exam_score=exam_score, feedback=feedback, nid=str(uuid4()),
            pass_score=pass_score,
        )
    ).single()
    if record is None:
        raise NotFound()
    return _native(record["request"])


async def decline(session: AsyncSession, *, me: str, session_id: str) -> None:
    record = await (
        await session.run(
            """MATCH (s:Session {id: $sid, kind: 'patient'})-[:HAS_FEEDBACK_REQUEST]->(fr:FeedbackRequest {reviewer_id: $me})
               WHERE fr.status = 'open'
               SET fr.status = 'declined', fr.declined_at = datetime()
               WITH s, fr
               OPTIONAL MATCH (asked:Notification {request_id: fr.id, user_id: $me})
               DETACH DELETE asked
               CREATE (:Notification {id: $nid, user_id: s.user_id, kind: 'declined', request_id: fr.id,
                       session_id: s.id, actor_id: $me, created_at: datetime()})
               RETURN count(*) AS n""",
            sid=session_id, me=me, nid=str(uuid4()),
        )
    ).single()
    if not record or not record["n"]:
        raise NotFound()
