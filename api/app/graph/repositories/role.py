"""Repository for Role nodes."""
from __future__ import annotations

from neo4j import AsyncSession

from app.graph import keys

from app.schemas.catalog import RoleOut

LIST_ROLES_BY_COMPANY = """
MATCH (c:Company {name: $company_name})
OPTIONAL MATCH (c)-[:HAS_ROLE]->(r:Role)
WITH c, r ORDER BY r.title
// Grouping by c: no company -> no row (404), company without roles -> [].
RETURN c.name AS company, collect({
    id: r.id, title: r.title, seniority: r.seniority, description: r.description,
    skills: coalesce(r.skills, [])
}) AS roles
"""


async def list_roles_by_company(
    session: AsyncSession, company_name: str
) -> list[RoleOut] | None:
    """Roles of a company (may be empty), or None if the company doesn't exist."""
    result = await session.run(LIST_ROLES_BY_COMPANY, company_name=company_name)
    record = await result.single()
    if record is None:
        return None
    return [RoleOut(**row) for row in record["roles"] if row["id"]]


FETCH_ROLE_CONTEXT = """
MATCH (c:Company)-[:HAS_ROLE]->(r:Role {id: $role_id})
OPTIONAL MATCH (r)-[:HAS_PROJECT]->(p:Project {id: $project_id})
RETURN c.name AS company_name, r.title AS role_title,
       coalesce(r.skills, []) AS role_skills,
       p.name AS project_name, p.focus AS project_focus, p.tech_stack AS project_tech_stack
"""

# Skills shared by colleagues: merged (case-insensitive), capped, never overwritten.
ADD_ROLE_SKILLS = """
MATCH (r:Role {id: $role_id})
SET r.skills = $skills, r.skills_updated_by = $user_id, r.skills_updated_at = datetime()
"""

MAX_ROLE_SKILLS = 30


async def add_role_skills(session: AsyncSession, role_id: str, skills: list[str], user_id: str) -> None:
    context = await fetch_role_context(session, role_id=role_id, project_id=None)
    if context is None:
        return
    merged: dict[str, str] = {}
    for skill in [*context["role_skills"], *skills]:  # stored spelling wins
        merged.setdefault(keys.skill_key(skill), skill)
    await session.run(
        ADD_ROLE_SKILLS, role_id=role_id, skills=list(merged.values())[:MAX_ROLE_SKILLS], user_id=user_id
    )


async def fetch_role_context(
    session: AsyncSession, *, role_id: str, project_id: str | None
) -> dict | None:
    """Company / role / project names for prompts. None if the role doesn't exist."""
    result = await session.run(
        FETCH_ROLE_CONTEXT, role_id=role_id, project_id=project_id or "__none__"
    )
    record = await result.single()
    if record is None:
        return None
    data = record.data()
    data["project_tech_stack"] = data["project_tech_stack"] or []
    return data
