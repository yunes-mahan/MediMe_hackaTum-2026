"""Migration 004: Question.borrow_scope (generic / industry / company).

Decides whether other companies' roles may borrow a question. Unlabelled
questions are never borrowed, so this must run once.

Idempotent: only questions without a label are classified.
Run from api/:  uv run python -m scripts.migrations.m004_borrow_scope
"""
from __future__ import annotations

import asyncio

from neo4j import AsyncGraphDatabase

from app.config import get_settings
from app.services.azure_openai import get_azure_openai_client
from app.services.question_classify import classify_borrow_scope

UNLABELLED = """
MATCH (c:Company)-[:HAS_ROLE]->(r:Role)
CALL (r) {
    MATCH (r)-[:ASKS]->(q:Question) RETURN q
    UNION
    MATCH (r)-[:HAS_PROJECT]->(:Project)-[:ASKS]->(q:Question) RETURN q
}
WITH DISTINCT q, c, r WHERE q.borrow_scope IS NULL
RETURN q.id AS id, q.text AS text, c.name AS company, r.title AS role
"""

SET_LABELS = """
UNWIND $rows AS row
MATCH (q:Question {id: row.id})
SET q.borrow_scope = row.label
REMOVE q.company_specific  // superseded first attempt (yes/no)
"""


async def main() -> None:
    settings = get_settings()
    driver = AsyncGraphDatabase.driver(
        settings.neo4j_uri, auth=(settings.neo4j_user, settings.neo4j_password)
    )
    async with driver.session(database=settings.neo4j_database) as session:
        todo = await (await session.run(UNLABELLED)).data()
        labels = await classify_borrow_scope(
            get_azure_openai_client(), [(q["text"], q["company"], q["role"]) for q in todo]
        )
        rows = [{"id": q["id"], "label": label} for q, label in zip(todo, labels) if label is not None]
        await session.run(SET_LABELS, rows=rows)
        for q, label in zip(todo, labels):
            print(f"{label or 'NO LABEL':9} {q['company']:>10}  {q['text'][:70]}")
        print(f"labelled {len(rows)} of {len(todo)}")
    await driver.close()


if __name__ == "__main__":
    asyncio.run(main())
