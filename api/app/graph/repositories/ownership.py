"""Which company an item belongs to, for company-scoped permissions."""
from __future__ import annotations

from typing import Literal

from neo4j import AsyncSession

Kind = Literal["question", "role", "tip", "interviewer", "video", "company"]

# Each returns exactly one row (company may be null) if the item exists, none if not.
_QUERIES: dict[str, str] = {
    "question": """
        CALL () {
            MATCH (c:Company)-[:HAS_ROLE]->(:Role)-[:ASKS]->(:Question {id: $key}) RETURN c
            UNION
            MATCH (c:Company)-[:HAS_ROLE]->(:Role)-[:HAS_PROJECT]->(:Project)-[:ASKS]->(:Question {id: $key}) RETURN c
            UNION
            MATCH (c:Company)-[:ASKS]->(:Question {id: $key}) RETURN c
        }
        RETURN c.name AS company LIMIT 1""",
    "role": "MATCH (c:Company)-[:HAS_ROLE]->(:Role {id: $key}) RETURN c.name AS company",
    "tip": """
        MATCH (t:Tip {id: $key})-[:FOR]->(scope)
        OPTIONAL MATCH (rc:Company)-[:HAS_ROLE]->(scope)
        RETURN coalesce(rc.name, CASE WHEN scope:Company THEN scope.name END) AS company""",
    "interviewer": """
        MATCH (iv:Interviewer {id: $key})
        OPTIONAL MATCH (iv)-[:WORKS_AT]->(c:Company)
        RETURN c.name AS company LIMIT 1""",
    "video": """
        MATCH (v:Video {id: $key})
        OPTIONAL MATCH (v)-[:ABOUT]->(c:Company)
        RETURN c.name AS company""",
    "company": "MATCH (c:Company {name: $key}) RETURN c.name AS company",
}


class NotFound(LookupError):
    pass


async def company_of(session: AsyncSession, kind: Kind, key: str) -> str | None:
    """The company name (None for items of no company, e.g. a general video).
    Raises NotFound for a missing item, so callers answer 404 before checking permissions."""
    record = await (await session.run(_QUERIES[kind], key=key)).single()
    if record is None:
        raise NotFound(f"{kind} '{key}'")
    return record["company"]
