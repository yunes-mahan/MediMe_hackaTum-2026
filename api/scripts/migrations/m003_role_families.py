"""Migration 003: canonical job family on every role (for borrowing questions).

Roles are processed one at a time so each new family is offered to the next role
("MLE" after "ML Engineer" reuses "Machine Learning Engineer").

Idempotent: roles that already have a family are skipped. To redo one, remove
its `family` property and run again.
Run from api/:  uv run python -m scripts.migrations.m003_role_families
"""
from __future__ import annotations

import asyncio

from neo4j import AsyncGraphDatabase

from app.config import get_settings
from app.services.azure_openai import get_azure_openai_client
from app.services.role_family import assign_family


async def main() -> None:
    settings = get_settings()
    driver = AsyncGraphDatabase.driver(
        settings.neo4j_uri, auth=(settings.neo4j_user, settings.neo4j_password)
    )
    client = get_azure_openai_client()
    async with driver.session(database=settings.neo4j_database) as session:
        await session.run("CREATE INDEX role_family IF NOT EXISTS FOR (r:Role) ON (r.family)")
        families = [
            r["f"]
            for r in await (
                await session.run("MATCH (r:Role) WHERE r.family IS NOT NULL RETURN DISTINCT r.family AS f")
            ).data()
        ]
        todo = await (
            await session.run(
                """MATCH (c:Company)-[:HAS_ROLE]->(r:Role) WHERE r.family IS NULL
                   RETURN r.id AS id, r.title AS title, r.description AS description, c.name AS company
                   ORDER BY r.id"""
            )
        ).data()
        for role in todo:
            family = await assign_family(
                client, title=role["title"], description=role["description"], existing_families=families
            )
            await session.run("MATCH (r:Role {id: $id}) SET r.family = $family", id=role["id"], family=family)
            if family not in families:
                families.append(family)
            print(f"{role['company']:>12} / {role['title']:<20} -> {family}")
        print(f"roles updated: {len(todo)}, families: {sorted(families)}")
    await driver.close()


if __name__ == "__main__":
    asyncio.run(main())
