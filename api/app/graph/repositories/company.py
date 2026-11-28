"""Repository for Company nodes."""
from __future__ import annotations

from neo4j import AsyncSession

from app.graph import keys

from app.schemas.catalog import CompanyOut

LIST_COMPANIES = """
MATCH (c:Company)
OPTIONAL MATCH (i:Industry)-[:HAS_COMPANY]->(c)
RETURN
    c.name AS name,
    i.name AS industry,
    c.website AS website,
    c.hq AS hq
ORDER BY c.name
"""


async def list_companies(session: AsyncSession) -> list[CompanyOut]:
    """Return every company with its industry, alphabetical."""
    result = await session.run(LIST_COMPANIES)
    records = await result.data()
    return [CompanyOut(**row) for row in records]


# Search by name or industry. Two labelled branches so the name branch can use
# the text index on Company.name_key (migration m005); a single OR could not.
SEARCH_COMPANIES = """
CALL {
    MATCH (c:Company) WHERE c.name_key CONTAINS $q RETURN c
    UNION
    MATCH (i:Industry)-[:HAS_COMPANY]->(c:Company) WHERE toLower(i.name) CONTAINS $q RETURN c
}
OPTIONAL MATCH (i:Industry)-[:HAS_COMPANY]->(c)
RETURN c.name AS name, i.name AS industry, c.website AS website, c.hq AS hq
// Names starting with the query first ("bm" -> BMW before "IBM").
ORDER BY CASE WHEN c.name_key STARTS WITH $q THEN 0 ELSE 1 END, c.name
LIMIT toInteger($limit)
"""


async def search_companies(
    session: AsyncSession, query: str, limit: int
) -> tuple[list[CompanyOut], bool]:
    """Companies matching `query` (case-insensitive), at most `limit`; has_more if cut off."""
    q = keys.normalize(query)
    if not q:
        result = await session.run(LIST_COMPANIES + "\nLIMIT toInteger($limit)", limit=limit + 1)
    else:
        result = await session.run(SEARCH_COMPANIES, q=q, limit=limit + 1)
    rows = [CompanyOut(**row) for row in await result.data()]
    return rows[:limit], len(rows) > limit
