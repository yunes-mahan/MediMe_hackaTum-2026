"""Migration 008: Good to know entries and question languages.

- Existing Tip nodes (role tips typed by hand) become Good to know entries:
  kind "preparation", times_reported 1, a language and a fingerprint.
- Questions without a language get one (gpt-4o-mini, batches of 50, EU).

Dry run by default: prints what would change. Writes only with --apply.
Idempotent: only tips without a kind and questions without a language are touched.
Run from api/:  uv run python -m scripts.migrations.m008_good_to_know [--apply]
"""
from __future__ import annotations

import argparse
import asyncio

from neo4j import AsyncGraphDatabase

from app.config import get_settings
from app.services.azure_openai import get_azure_openai_client
from app.services.embeddings import embed, embedding_model
from app.services.question_classify import classify_questions

OLD_TIPS = """
MATCH (t:Tip)-[:FOR]->(r:Role)<-[:HAS_ROLE]-(c:Company)
WHERE t.kind IS NULL
RETURN t.id AS id, t.text AS text, c.name AS company, r.title AS role
"""

SET_TIP = """
MATCH (t:Tip {id: $id})
SET t.kind = 'preparation', t.times_reported = coalesce(t.times_reported, 1),
    t.language = $language, t.embedding_model = $embedding_model
WITH t
CALL db.create.setNodeVectorProperty(t, 'embedding', $vector)
"""

NO_LANGUAGE = """
MATCH (c:Company)-[:HAS_ROLE]->(r:Role)
CALL (r) {
    MATCH (r)-[:ASKS]->(q:Question) RETURN q
    UNION
    MATCH (r)-[:HAS_PROJECT]->(:Project)-[:ASKS]->(q:Question) RETURN q
}
WITH DISTINCT q, c, r WHERE q.language IS NULL
RETURN q.id AS id, q.text AS text, c.name AS company, r.title AS role
"""

SET_LANGUAGES = """
UNWIND $rows AS row
MATCH (q:Question {id: row.id})
SET q.language = row.language
"""


async def main(apply: bool) -> None:
    settings = get_settings()
    client = get_azure_openai_client()
    driver = AsyncGraphDatabase.driver(settings.neo4j_uri, auth=(settings.neo4j_user, settings.neo4j_password))
    print(f"{'APPLY' if apply else 'DRY RUN'} on {settings.neo4j_uri}")
    async with driver.session(database=settings.neo4j_database) as session:
        tips = await (await session.run(OLD_TIPS)).data()
        questions = await (await session.run(NO_LANGUAGE)).data()

        tip_labels = await classify_questions(client, [(t["text"], t["company"], t["role"]) for t in tips])
        tip_vectors = await embed(client, [t["text"] for t in tips]) if tips else []
        for tip, labels in zip(tips, tip_labels):
            print(f"tip      {labels.language or '?':3} {tip['company']:>12}  {tip['text'][:70]}")

        q_labels = await classify_questions(client, [(q["text"], q["company"], q["role"]) for q in questions])
        rows = [{"id": q["id"], "language": l.language} for q, l in zip(questions, q_labels) if l.language]
        for q, labels in zip(questions, q_labels):
            print(f"question {labels.language or '?':3} {q['company']:>12}  {q['text'][:70]}")

        if apply:
            for tip, labels, vector in zip(tips, tip_labels, tip_vectors):
                await session.run(
                    SET_TIP, id=tip["id"], language=labels.language, vector=vector, embedding_model=embedding_model()
                )
            await session.run(SET_LANGUAGES, rows=rows)
        print(
            f"tips: {len(tips)} to convert; questions: {len(rows)} of {len(questions)} with a language"
            + ("" if apply else "  (dry run: nothing written, use --apply)")
        )
    await driver.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--apply", action="store_true", help="write the changes (default: dry run)")
    asyncio.run(main(parser.parse_args().apply))
