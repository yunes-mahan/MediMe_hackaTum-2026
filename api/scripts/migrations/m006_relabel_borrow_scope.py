"""Migration 006: re-label Question.borrow_scope with the corrected prompt.

The first prompt said "when unsure, pick the narrower label", so many generic
questions (e.g. "Can you talk through your CV?") were labelled "company" and
never borrowed. This classifies every labelled question again.

Dry run by default (prints what would change); --apply writes the changes.
Run from api/:  uv run python -m scripts.migrations.m006_relabel_borrow_scope [--apply]
"""
from __future__ import annotations

import asyncio
import sys

from neo4j import AsyncGraphDatabase

from app.config import get_settings
from app.services.azure_openai import get_azure_openai_client
from app.services.question_classify import classify_borrow_scope

ALL_QUESTIONS = """
MATCH (c:Company)-[:HAS_ROLE]->(r:Role)
CALL (r) {
    MATCH (r)-[:ASKS]->(q:Question) RETURN q
    UNION
    MATCH (r)-[:HAS_PROJECT]->(:Project)-[:ASKS]->(q:Question) RETURN q
}
WITH DISTINCT q, c, r
RETURN q.id AS id, q.text AS text, q.borrow_scope AS current, c.name AS company, r.title AS role
ORDER BY company, role
"""

SET_LABELS = """
UNWIND $rows AS row
MATCH (q:Question {id: row.id})
SET q.borrow_scope = row.label
"""


async def main(apply: bool) -> None:
    settings = get_settings()
    driver = AsyncGraphDatabase.driver(
        settings.neo4j_uri, auth=(settings.neo4j_user, settings.neo4j_password)
    )
    async with driver.session(database=settings.neo4j_database) as session:
        questions = await (await session.run(ALL_QUESTIONS)).data()
        labels = await classify_borrow_scope(
            get_azure_openai_client(), [(q["text"], q["company"], q["role"]) for q in questions]
        )
        changes = [
            {"id": q["id"], "label": label}
            for q, label in zip(questions, labels)
            if label is not None and label != q["current"]
        ]
        for q, label in zip(questions, labels):
            mark = "  " if label == q["current"] else "->"
            print(f"{q['current'] or '-':8} {mark} {label or 'NO LABEL':8} {q['company']:>10}  {q['text'][:65]}")
        print(f"{len(changes)} of {len(questions)} labels change")
        if apply and changes:
            await session.run(SET_LABELS, rows=changes)
            print("applied")
        elif changes:
            print("dry run: nothing written (use --apply)")
    await driver.close()


if __name__ == "__main__":
    asyncio.run(main("--apply" in sys.argv))
