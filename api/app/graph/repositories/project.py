"""Repository for Project nodes."""
from __future__ import annotations

from neo4j import AsyncSession

from app.schemas.catalog import ProjectOut

LIST_PROJECTS_BY_ROLE = """
MATCH (r:Role {id: $role_id})-[:HAS_PROJECT]->(p:Project)
RETURN
    p.id AS id,
    p.name AS name,
    p.focus AS focus,
    coalesce(p.tech_stack, []) AS tech_stack
ORDER BY p.name
"""


async def list_projects_by_role(
    session: AsyncSession, role_id: str
) -> list[ProjectOut]:
    """Return all projects attached to the given role."""
    result = await session.run(LIST_PROJECTS_BY_ROLE, role_id=role_id)
    records = await result.data()
    return [ProjectOut(**row) for row in records]
