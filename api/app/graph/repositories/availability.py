"""How many questions an interview for a role could use (own + borrowable)."""
from __future__ import annotations

from neo4j import AsyncSession

from app.graph import keys

OWN_COUNT = """
MATCH (c:Company)-[:HAS_ROLE]->(r:Role {id: $role_id})
OPTIONAL MATCH (ind:Industry)-[:HAS_COMPANY]->(c)
CALL (r, c) {
    // Own = the role's, its projects' and the company's questions for all roles.
    OPTIONAL CALL (r, c) {
        MATCH (r)-[:ASKS]->(q:Question) RETURN q
        UNION
        MATCH (r)-[:HAS_PROJECT]->(:Project)-[:ASKS]->(q:Question) RETURN q
        UNION
        MATCH (c)-[:ASKS]->(q:Question) RETURN q
    }
    WITH q WHERE q IS NULL OR q.merged_into IS NULL
    RETURN count(DISTINCT q) AS own
}
RETURN own, r.family AS family, c.name_key AS company_key, ind.name AS industry
"""

# Same family at other companies, with the same scope rules as borrowing:
# generic anywhere, industry-specific only within the same industry.
BORROWABLE = """
MATCH (oc:Company)-[:HAS_ROLE]->(other:Role {family: $family})
WHERE oc.name_key <> $company_key
OPTIONAL MATCH (oind:Industry)-[:HAS_COMPANY]->(oc)
WITH other, oc, $industry IS NOT NULL AND toLower(oind.name) = toLower($industry) AS same_industry
CALL (other) {
    MATCH (other)-[:ASKS]->(q:Question) RETURN q
    UNION
    MATCH (other)-[:HAS_PROJECT]->(:Project)-[:ASKS]->(q:Question) RETURN q
}
WITH q, other, oc, same_industry
WHERE (q.borrow_scope = 'generic' OR (q.borrow_scope = 'industry' AND same_industry)) AND q.merged_into IS NULL
RETURN count(DISTINCT q) AS borrowable,
       collect(DISTINCT other.title + ' at ' + oc.name) AS sources
"""


async def for_existing_role(session: AsyncSession, role_id: str) -> dict | None:
    record = await (await session.run(OWN_COUNT, role_id=role_id)).single()
    if record is None:
        return None
    borrow = await _borrowable(session, record["family"], record["company_key"], record["industry"])
    return {"own": record["own"], "family": record["family"], **borrow}


async def for_new_role(
    session: AsyncSession, *, family: str | None, company_name: str, industry: str | None
) -> dict:
    borrow = await _borrowable(session, family, keys.normalize(company_name), industry)
    return {"own": 0, "family": family, **borrow}


async def _borrowable(
    session: AsyncSession, family: str | None, company_key: str, industry: str | None
) -> dict:
    if not family:
        return {"borrowable": 0, "sources": []}
    record = await (
        await session.run(BORROWABLE, family=family, company_key=company_key, industry=industry)
    ).single()
    return {"borrowable": record["borrowable"], "sources": sorted(record["sources"])[:5]}
