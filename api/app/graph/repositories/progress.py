"""Reads for the Progress page: the person's kept live interviews that have a report."""
from __future__ import annotations

from neo4j import AsyncSession

from app.graph.repositories.history import _VISIBLE


async def reported_interviews(session: AsyncSession, user_id: str) -> list[dict]:
    """Oldest first, with each included question's type (the scores live in the report JSON)."""
    rows = await (
        await session.run(
            f"""MATCH (s:Session) WHERE {_VISIBLE} AND s.feedback_json IS NOT NULL
                OPTIONAL MATCH (s)-[:FOR]->(:Role)<-[:HAS_ROLE]-(c:Company)
                OPTIONAL MATCH (s)-[:INCLUDES]->(q:Question)
                WITH s, c, collect({{id: q.id, type: q.type}}) AS questions
                RETURN s.id AS session_id, s.started_at AS started_at, c.name AS company_name,
                       s.feedback_json AS feedback_json, questions
                ORDER BY s.started_at LIMIT 500""",
            user_id=user_id,
        )
    ).data()
    for row in rows:
        row["started_at"] = row["started_at"].to_native()
        row["types"] = {q["id"]: q["type"] for q in row.pop("questions") if q["id"]}
    return rows
