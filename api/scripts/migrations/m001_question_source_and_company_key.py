"""Migration 001: question provenance + case-insensitive company uniqueness.

- Question.source: existing questions become 'contributed' (they are seed data;
  real-interview imports will outrank them).
- Company.name_key: normalized name with a uniqueness constraint, so 'BMW' and
  ' bmw ' can never both exist, even under concurrent requests.

Idempotent: safe to run more than once.
Run from api/:  uv run python -m scripts.migrations.m001_question_source_and_company_key
"""
from __future__ import annotations

import asyncio

from app.config import get_settings
from app.graph.keys import normalize
from neo4j import AsyncGraphDatabase

SET_QUESTION_SOURCE = """
MATCH (q:Question) WHERE q.source IS NULL
SET q.source = 'contributed'
RETURN count(q) AS updated
"""

LIST_COMPANIES = "MATCH (c:Company) RETURN c.name AS name"

SET_NAME_KEY = """
MATCH (c:Company {name: $name})
SET c.name_key = $name_key
"""

CREATE_CONSTRAINT = """
CREATE CONSTRAINT company_name_key IF NOT EXISTS
FOR (c:Company) REQUIRE c.name_key IS UNIQUE
"""


async def main() -> None:
    settings = get_settings()
    driver = AsyncGraphDatabase.driver(
        settings.neo4j_uri, auth=(settings.neo4j_user, settings.neo4j_password)
    )
    async with driver.session(database=settings.neo4j_database) as session:
        result = await session.run(SET_QUESTION_SOURCE)
        print("questions given source='contributed':", (await result.single())["updated"])

        names = [r["name"] for r in await (await session.run(LIST_COMPANIES)).data()]
        keys = [normalize(n) for n in names]
        duplicates = {k for k in keys if keys.count(k) > 1}
        if duplicates:
            raise SystemExit(f"Resolve duplicate companies first: {sorted(duplicates)}")
        for name in names:
            await session.run(SET_NAME_KEY, name=name, name_key=normalize(name))
        print("companies given name_key:", len(names))

        await session.run(CREATE_CONSTRAINT)
        print("constraint company_name_key: ensured")
    await driver.close()


if __name__ == "__main__":
    asyncio.run(main())
