"""Calls with a patient: Session nodes of kind 'patient', linked to their case.

A call expires after the student's keep time (expires_at); the cleanup job
deletes expired calls with their shares and notifications.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from uuid import uuid4

from neo4j import AsyncSession

from app.graph.repositories.notifications import DROP_SHARES
from app.schemas.call import CallEndIn

# Bump when the stored transcript shape changes, so readers can migrate old data.
TRANSCRIPT_VERSION = 1

CREATE = """
MATCH (c:PatientCase {id: $case_id}) WHERE c.status = 'published'
CREATE (s:Session {
    id: $session_id, kind: 'patient', user_id: $user_id, case_id: c.id, language: $language,
    duration_minutes: $duration_minutes, started_at: datetime($started_at),
    expires_at: CASE WHEN $retention_days IS NULL THEN null
                     ELSE datetime($started_at) + duration({days: $retention_days}) END
})
CREATE (s)-[:WITH_CASE]->(c)
RETURN s.id AS id
"""


async def create(
    session: AsyncSession,
    *,
    user_id: str,
    case_id: str,
    language: str,
    duration_minutes: int,
    retention_days: int | None,
) -> tuple[str, datetime] | None:
    """A new call with a published case; None if the case does not exist or is a draft."""
    session_id, started_at = str(uuid4()), datetime.now(timezone.utc)
    record = await (
        await session.run(
            CREATE, session_id=session_id, user_id=user_id, case_id=case_id, language=language,
            duration_minutes=duration_minutes, started_at=started_at.isoformat(), retention_days=retention_days,
        )
    ).single()
    return (session_id, started_at) if record else None


async def get(session: AsyncSession, *, session_id: str, user_id: str) -> dict | None:
    """The call if it belongs to this user."""
    record = await (
        await session.run(
            """MATCH (s:Session {id: $id, user_id: $user_id, kind: 'patient'})
               RETURN s.id AS id, s.case_id AS case_id, s.language AS language,
                      s.duration_minutes AS duration_minutes, s.started_at AS started_at,
                      s.ended_at IS NOT NULL AS ended, s.end_reason AS end_reason, s.transcript_json AS transcript_json,
                      s.feedback_json AS feedback_json, s.recording_name AS recording_name,
                      s.recording_type AS recording_type""",
            id=session_id, user_id=user_id,
        )
    ).single()
    if record is None:
        return None
    data = dict(record)
    data["started_at"] = data["started_at"].to_native()
    return data


SAVE_FEEDBACK = """
MATCH (s:Session {id: $session_id, user_id: $user_id, kind: 'patient'})
// Lock first so concurrent requests are serialised; the first write wins.
SET s._feedback_lock = true
REMOVE s._feedback_lock
WITH s, s.feedback_json IS NOT NULL AS already
FOREACH (_ IN CASE WHEN already THEN [] ELSE [1] END |
    SET s.feedback_json = $feedback_json, s.score = $score, s.graded_at = datetime()
)
WITH s, already
// Done at the pass score or more: (:User)-[:COMPLETED {best_score}]->(:PatientCase).
OPTIONAL MATCH (u:User {id: $user_id}), (c:PatientCase {id: s.case_id})
FOREACH (_ IN CASE WHEN NOT already AND $score >= $pass_score AND c IS NOT NULL THEN [1] ELSE [] END |
    MERGE (u)-[r:COMPLETED]->(c)
    ON CREATE SET r.best_score = $score, r.first_at = datetime()
    SET r.best_score = CASE WHEN $score > r.best_score THEN $score ELSE r.best_score END,
        r.last_at = datetime()
)
RETURN s.feedback_json AS feedback_json
"""


async def save_feedback(
    session: AsyncSession, *, session_id: str, user_id: str, feedback_json: str, score: int, pass_score: int
) -> str | None:
    """Store the feedback once (and mark the case done at the pass score); returns what is stored."""

    async def write(tx):
        record = await (
            await tx.run(SAVE_FEEDBACK, session_id=session_id, user_id=user_id, feedback_json=feedback_json,
                         score=score, pass_score=pass_score)
        ).single()
        return record["feedback_json"] if record else None

    return await session.execute_write(write)


async def list_mine(session: AsyncSession, user_id: str, limit: int = 50) -> list[dict]:
    """The student's calls, newest first (expired ones are hidden, as in the history)."""
    result = await session.run(
        """MATCH (s:Session {user_id: $user_id, kind: 'patient'})-[:WITH_CASE]->(c:PatientCase)
           WHERE s.expires_at IS NULL OR s.expires_at > datetime()
           RETURN s.id AS session_id, c.id AS case_id, c.title AS case_title, c.patient_name AS patient_name,
                  s.language AS language, s.started_at AS started_at, s.ended_at IS NOT NULL AS ended,
                  s.score AS score, s.duration_ms AS duration_ms, s.end_reason AS end_reason,
                  s.recording_name IS NOT NULL AS has_recording,
                  COUNT { (s)-[:HAS_FEEDBACK_REQUEST]->(:FeedbackRequest) } AS shares
           ORDER BY s.started_at DESC LIMIT $limit""",
        user_id=user_id, limit=limit,
    )
    rows = await result.data()
    for row in rows:
        row["started_at"] = row["started_at"].to_native()
    return rows


async def progress(session: AsyncSession, user_id: str) -> list[dict]:
    """Every published case with this student's best score, attempts and whether it is done."""
    result = await session.run(
        """MATCH (c:PatientCase {status: 'published'})-[:IN_SPECIALTY]->(sp:Specialty)
           OPTIONAL MATCH (:User {id: $user_id})-[done:COMPLETED]->(c)
           OPTIONAL MATCH (s:Session {user_id: $user_id, kind: 'patient', case_id: c.id})
           WHERE s.score IS NOT NULL
           WITH c, sp, done, count(s) AS attempts, max(s.score) AS best_session
           RETURN c.id AS case_id, sp.key AS specialty, attempts,
                  CASE WHEN done IS NOT NULL AND done.best_score > coalesce(best_session, 0)
                       THEN done.best_score ELSE best_session END AS best_score,
                  done IS NOT NULL AS done""",
        user_id=user_id,
    )
    return await result.data()


END = """
MATCH (s:Session {id: $session_id, user_id: $user_id, kind: 'patient'})
// Take the write lock before reading ended_at: two end requests are serialised, the first one writes.
SET s._end_lock = true
REMOVE s._end_lock
WITH s, s.ended_at IS NOT NULL AS already_ended
FOREACH (_ IN CASE WHEN already_ended THEN [] ELSE [1] END |
    SET s.ended_at = datetime($ended_at),
        s.end_reason = $end_reason,
        s.duration_ms = $duration_ms,
        s.transcript_json = $transcript_json,
        s.transcript_version = $transcript_version
)
RETURN s.ended_at AS ended_at, s.end_reason AS end_reason, already_ended
"""


async def end(session: AsyncSession, *, session_id: str, user_id: str, body: CallEndIn) -> dict | None:
    """Store the transcript once. None if the call does not exist for this user."""
    params = {
        "session_id": session_id,
        "user_id": user_id,
        "ended_at": datetime.now(timezone.utc).isoformat(),
        "end_reason": body.end_reason,
        "duration_ms": body.duration_ms,
        # Neo4j properties cannot hold nested maps; the transcript is read as a whole.
        "transcript_json": json.dumps([line.model_dump() for line in body.transcript], ensure_ascii=False),
        "transcript_version": TRANSCRIPT_VERSION,
    }

    async def write(tx) -> dict | None:
        record = await (await tx.run(END, **params)).single()
        if record is None:
            return None
        return {
            "ended_at": record["ended_at"].to_native(),
            "end_reason": record["end_reason"],
            "already_ended": record["already_ended"],
        }

    return await session.execute_write(write)


async def set_recording(
    session: AsyncSession, *, session_id: str, user_id: str, name: str, size: int, content_type: str
) -> bool:
    """Attach a checked upload to the owner's ended call."""
    record = await (
        await session.run(
            """MATCH (s:Session {id: $id, user_id: $user_id, kind: 'patient'}) WHERE s.ended_at IS NOT NULL
               SET s.recording_name = $name, s.recording_size = $size, s.recording_type = $content_type,
                   s.recording_saved_at = datetime()
               RETURN s.id AS id""",
            id=session_id, user_id=user_id, name=name, size=size, content_type=content_type,
        )
    ).single()
    return record is not None


async def delete_all_for_user(session: AsyncSession, user_id: str) -> list[str]:
    """Every call of the person, with shares, notifications and done marks; returns recordings to delete."""
    record = await (
        await session.run(
            f"""MATCH (s:Session {{user_id: $user_id}})
                WITH collect(s) AS calls, [x IN collect(s.recording_name) WHERE x IS NOT NULL] AS names
                CALL (calls) {{
                    UNWIND calls AS s
                    {DROP_SHARES}
                    DETACH DELETE s
                }}
                RETURN names""",
            user_id=user_id,
        )
    ).single()
    await session.run("MATCH (:User {id: $user_id})-[r:COMPLETED]->() DELETE r", user_id=user_id)
    return record["names"] if record else []


async def expired(session: AsyncSession, batch: int = 500) -> list[dict]:
    """Calls past their keep time: id and recording file, if any."""
    result = await session.run(
        """MATCH (s:Session) WHERE s.expires_at IS NOT NULL AND s.expires_at <= datetime()
           RETURN s.id AS id, s.recording_name AS recording_name LIMIT $batch""",
        batch=batch,
    )
    return await result.data()


async def delete_call(session: AsyncSession, session_id: str) -> None:
    """One call with its shares and notifications (the recording file is the caller's job)."""
    await session.run(
        f"""MATCH (s:Session {{id: $id}})
            CALL (s) {{
                {DROP_SHARES}
            }}
            DETACH DELETE s""",
        id=session_id,
    )


async def delete_mine(session: AsyncSession, *, session_id: str, user_id: str) -> tuple[bool, str | None]:
    """The owner deletes a call (shares and notifications go with it). Returns (deleted, recording file).
    A case marked done stays done."""
    record = await (
        await session.run(
            f"""MATCH (s:Session {{id: $id, user_id: $user_id, kind: 'patient'}})
                WITH s, s.recording_name AS recording
                CALL (s) {{
                    {DROP_SHARES}
                }}
                DETACH DELETE s
                RETURN recording""",
            id=session_id, user_id=user_id,
        )
    ).single()
    return (record is not None, record["recording"] if record else None)


async def graded(session: AsyncSession, user_id: str) -> list[dict]:
    """The student's graded calls, oldest first (expired ones excluded), with the stored feedback."""
    result = await session.run(
        """MATCH (s:Session {user_id: $user_id, kind: 'patient'})-[:WITH_CASE]->(c:PatientCase)
           WHERE s.feedback_json IS NOT NULL AND (s.expires_at IS NULL OR s.expires_at > datetime())
           RETURN s.id AS session_id, c.id AS case_id, c.title AS case_title, s.started_at AS started_at,
                  s.score AS score, s.feedback_json AS feedback_json
           ORDER BY s.started_at""",
        user_id=user_id,
    )
    rows = await result.data()
    for row in rows:
        row["started_at"] = row["started_at"].to_native()
    return rows


async def open_case_for_tasks(session: AsyncSession, user_id: str, tasks: list[str]) -> dict | None:
    """A published patient that practises one of these conversation types, preferably not done yet."""
    record = await (
        await session.run(
            """MATCH (c:PatientCase {status: 'published'})-[p:PRACTISES]->(t:CommunicationTask) WHERE t.key IN $tasks
               OPTIONAL MATCH (:User {id: $user_id})-[d:COMPLETED]->(c)
               RETURN c.id AS case_id, c.title AS title
               ORDER BY d IS NULL DESC, p.primary DESC, c.difficulty LIMIT 1""",
            user_id=user_id, tasks=tasks,
        )
    ).single()
    return record.data() if record else None


async def get_notes(session: AsyncSession, *, session_id: str, user_id: str) -> tuple[bool, str | None, str | None]:
    """(call exists, its notes, the notes of the student's previous call with the same patient)."""
    record = await (
        await session.run(
            """MATCH (s:Session {id: $id, user_id: $user_id, kind: 'patient'})
               OPTIONAL MATCH (p:Session {user_id: $user_id, kind: 'patient', case_id: s.case_id})
               WHERE p.id <> s.id AND p.notes_json IS NOT NULL AND p.started_at < s.started_at
               WITH s, p ORDER BY p.started_at DESC LIMIT 1
               RETURN s.notes_json AS notes, p.notes_json AS previous""",
            id=session_id, user_id=user_id,
        )
    ).single()
    if record is None:
        return False, None, None
    return True, record["notes"], record["previous"]


async def set_notes(session: AsyncSession, *, session_id: str, user_id: str, notes_json: str) -> bool:
    record = await (
        await session.run(
            """MATCH (s:Session {id: $id, user_id: $user_id, kind: 'patient'})
               SET s.notes_json = $notes, s.notes_at = datetime()
               RETURN s.id AS id""",
            id=session_id, user_id=user_id, notes=notes_json,
        )
    ).single()
    return record is not None


async def recording_names(session: AsyncSession) -> set[str]:
    """Every recording file still attached to a call (for finding orphans)."""
    result = await session.run(
        "MATCH (s:Session) WHERE s.recording_name IS NOT NULL RETURN s.recording_name AS name"
    )
    return {row["name"] for row in await result.data()}
