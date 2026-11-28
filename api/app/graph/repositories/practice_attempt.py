"""A student's practice answers with their feedback, kept for their keep time (history)."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from neo4j import AsyncSession


async def save(
    session: AsyncSession, *, user_id: str, case_id: str, scenario_id: str, answer: str, feedback: dict,
    retention_days: int | None,
) -> str:
    attempt_id = str(uuid4())
    now = datetime.now(timezone.utc)
    expires = now + timedelta(days=retention_days) if retention_days else None
    await session.run(
        """CREATE (:PracticeAttempt {id: $id, user_id: $user_id, case_id: $case_id, scenario_key: $scenario,
                   answer: $answer, feedback_json: $feedback, rating: $rating, created_at: datetime($now),
                   expires_at: CASE WHEN $expires IS NULL THEN null ELSE datetime($expires) END})""",
        id=attempt_id, user_id=user_id, case_id=case_id, scenario=scenario_id, answer=answer,
        feedback=json.dumps(feedback, ensure_ascii=False), rating=feedback.get("rating"), now=now.isoformat(),
        expires=expires.isoformat() if expires else None,
    )
    return attempt_id


async def list_mine(session: AsyncSession, user_id: str, limit: int = 200) -> list[dict]:
    """Newest first, with the case and what the patient said (expired ones hidden)."""
    result = await session.run(
        """MATCH (a:PracticeAttempt {user_id: $user_id})
           WHERE a.expires_at IS NULL OR a.expires_at > datetime()
           OPTIONAL MATCH (c:PatientCase {id: a.case_id})
           OPTIONAL MATCH (c)-[:HAS_SCENARIO]->(s:PracticeScenario {key: a.scenario_key})
           RETURN a.id AS id, a.case_id AS case_id, c.title AS case_title, c.patient_name AS patient_name,
                  s.situation AS situation, s.patient_says AS patient_says, a.answer AS answer,
                  a.feedback_json AS feedback_json, a.created_at AS created_at
           ORDER BY a.created_at DESC LIMIT $limit""",
        user_id=user_id, limit=limit,
    )
    rows = await result.data()
    for row in rows:
        row["created_at"] = row["created_at"].to_native()
        row["feedback"] = json.loads(row.pop("feedback_json"))
    return rows


async def delete(session: AsyncSession, *, user_id: str, attempt_id: str) -> bool:
    record = await (
        await session.run(
            "MATCH (a:PracticeAttempt {id: $id, user_id: $user_id}) DELETE a RETURN count(*) AS n",
            id=attempt_id, user_id=user_id,
        )
    ).single()
    return bool(record and record["n"])


async def delete_all_for_user(session: AsyncSession, user_id: str) -> None:
    await session.run("MATCH (a:PracticeAttempt {user_id: $user_id}) DELETE a", user_id=user_id)


async def delete_expired(session: AsyncSession) -> int:
    record = await (
        await session.run(
            """MATCH (a:PracticeAttempt) WHERE a.expires_at IS NOT NULL AND a.expires_at <= datetime()
               WITH a LIMIT 5000 DELETE a RETURN count(*) AS n"""
        )
    ).single()
    return record["n"] if record else 0
