"""Migration 005: text index for company search (Company.name_key CONTAINS ...).

Idempotent. Run from api/:  uv run python -m scripts.migrations.m005_company_search_index
"""
from __future__ import annotations

import asyncio

from neo4j import AsyncGraphDatabase

from app.config import get_settings


async def main() -> None:
    settings = get_settings()
    driver = AsyncGraphDatabase.driver(
        settings.neo4j_uri, auth=(settings.neo4j_user, settings.neo4j_password)
    )
    async with driver.session(database=settings.neo4j_database) as session:
        await session.run(
            "CREATE TEXT INDEX company_name_key_text IF NOT EXISTS FOR (c:Company) ON (c.name_key)"
        )
        await session.run("CALL db.awaitIndexes(60)")
        print("text index company_name_key_text: ready")
    await driver.close()


if __name__ == "__main__":
    asyncio.run(main())
