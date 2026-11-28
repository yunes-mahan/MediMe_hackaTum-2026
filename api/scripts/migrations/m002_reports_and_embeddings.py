"""Migration 002: report records + meaning fingerprints for existing questions.

1. Report records: "times asked" is counted from (:Question)-[:HAS_REPORT]->(:Report).
   Each existing ASKED_BY link becomes one report (so counts stay the same);
   a question without ASKED_BY gets one report for its creation.
2. Embeddings: Question.embedding (+ embedding_model), so duplicate detection can
   find existing questions. Re-run after changing the embedding model: questions
   with a different embedding_model are re-embedded.
3. Vector index question_embedding (cosine) on Question.embedding.

Additive and idempotent (reports are keyed by migration_key; nothing is deleted).
Run from api/:  uv run python -m scripts.migrations.m002_reports_and_embeddings
"""
from __future__ import annotations

import asyncio

from neo4j import AsyncGraphDatabase

from app.config import get_settings
from app.services.azure_openai import get_azure_openai_client
from app.services.embeddings import DIMENSIONS, embed, embedding_model

REPORTS_FROM_ASKED_BY = """
MATCH (q:Question)-[a:ASKED_BY]->(iv:Interviewer)
MERGE (r:Report {migration_key: 'asked_by:' + elementId(a)})
  ON CREATE SET r.id = randomUUID(),
                r.source = coalesce(q.source, 'contributed'),
                r.original_text = q.text,
                r.date = a.date,
                r.note = a.note,
                r.created_by = coalesce(q.created_by, 'seed'),
                r.created_at = coalesce(q.created_at, datetime())
MERGE (q)-[:HAS_REPORT]->(r)
MERGE (r)-[:WITH_INTERVIEWER]->(iv)
RETURN count(r) AS n
"""

CREATION_REPORTS = """
MATCH (q:Question) WHERE NOT (q)-[:HAS_REPORT]->(:Report)
MERGE (r:Report {migration_key: 'created:' + q.id})
  ON CREATE SET r.id = randomUUID(),
                r.source = coalesce(q.source, 'contributed'),
                r.original_text = q.text,
                r.created_by = coalesce(q.created_by, 'seed'),
                r.created_at = coalesce(q.created_at, datetime())
MERGE (q)-[:HAS_REPORT]->(r)
RETURN count(r) AS n
"""

NEEDS_EMBEDDING = """
MATCH (q:Question)
WHERE q.embedding IS NULL OR q.embedding_model <> $model
RETURN q.id AS id, q.text AS text
"""

SET_EMBEDDING = """
UNWIND $rows AS row
MATCH (q:Question {id: row.id})
CALL db.create.setNodeVectorProperty(q, 'embedding', row.vector)
SET q.embedding_model = $model
"""

CREATE_INDEX = """
CREATE VECTOR INDEX question_embedding IF NOT EXISTS
FOR (q:Question) ON q.embedding
OPTIONS {indexConfig: {`vector.dimensions`: $dims, `vector.similarity_function`: 'cosine'}}
"""

COUNTS = """
MATCH (q:Question)
OPTIONAL MATCH (q)-[:HAS_REPORT]->(r:Report)
WITH q, count(r) AS reports
RETURN count(q) AS questions,
       sum(reports) AS reports,
       count(CASE WHEN q.embedding IS NOT NULL THEN 1 END) AS embedded
"""


async def main() -> None:
    settings = get_settings()
    driver = AsyncGraphDatabase.driver(
        settings.neo4j_uri, auth=(settings.neo4j_user, settings.neo4j_password)
    )
    async with driver.session(database=settings.neo4j_database) as session:
        before = (await (await session.run(COUNTS)).single()).data()
        print("before:", before)

        await session.run(
            "CREATE CONSTRAINT report_migration_key IF NOT EXISTS "
            "FOR (r:Report) REQUIRE r.migration_key IS UNIQUE"
        )
        await session.run(
            "CREATE CONSTRAINT report_id IF NOT EXISTS FOR (r:Report) REQUIRE r.id IS UNIQUE"
        )
        print("reports from ASKED_BY:", (await (await session.run(REPORTS_FROM_ASKED_BY)).single())["n"])
        print("creation reports:", (await (await session.run(CREATION_REPORTS)).single())["n"])

        model = embedding_model()
        todo = await (await session.run(NEEDS_EMBEDDING, model=model)).data()
        if todo:
            vectors = await embed(get_azure_openai_client(), [row["text"] for row in todo])
            await session.run(
                SET_EMBEDDING,
                rows=[{"id": row["id"], "vector": v} for row, v in zip(todo, vectors)],
                model=model,
            )
        print(f"questions embedded with {model}:", len(todo))

        await session.run(CREATE_INDEX, dims=DIMENSIONS)
        await session.run("CALL db.awaitIndexes(60)")
        print("vector index question_embedding: ready")

        after = (await (await session.run(COUNTS)).single()).data()
        print("after:", after)
    await driver.close()


if __name__ == "__main__":
    asyncio.run(main())
