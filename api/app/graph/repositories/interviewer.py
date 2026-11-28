"""Repository for Interviewer nodes."""
from __future__ import annotations

from neo4j import AsyncSession

from app.schemas.catalog import InterviewerOut

LIST_INTERVIEWERS_BY_ROLE = """
MATCH (r:Role {id: $role_id})<-[:HAS_ROLE]-(c:Company)<-[:WORKS_AT]-(iv:Interviewer)
OPTIONAL MATCH (iv)-[:HAS_STYLE]->(persona:InterviewerPersona)
RETURN
    iv.id    AS id,
    iv.name  AS name,
    iv.title AS title,
    iv.notes AS notes,
    persona.name AS persona_name
ORDER BY iv.name
"""


async def list_interviewers_by_role(
    session: AsyncSession, role_id: str
) -> list[InterviewerOut]:
    """Return interviewers at the company that owns this role."""
    result = await session.run(LIST_INTERVIEWERS_BY_ROLE, role_id=role_id)
    records = await result.data()
    return [InterviewerOut(**row) for row in records]
