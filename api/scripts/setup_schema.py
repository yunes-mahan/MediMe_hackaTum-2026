"""Prepare an empty Neo4j database (e.g. AuraDB) for the app. Idempotent.

Creates every uniqueness constraint and index the app relies on, and seeds the
interviewer personas (interview styles) from app/graph/seed/personas.json.
It never deletes or changes existing data.

Run from api/ against the database in .env:
    uv run python -m scripts.setup_schema
"""
from __future__ import annotations

import asyncio
import json
from pathlib import Path

from neo4j import AsyncGraphDatabase

from app.config import get_settings
from app.services.embeddings import DIMENSIONS

# Uniqueness: also what the app's duplicate handling and id lookups rely on.
CONSTRAINTS = {
    "company_name": "FOR (n:Company) REQUIRE n.name IS UNIQUE",
    "company_name_key": "FOR (n:Company) REQUIRE n.name_key IS UNIQUE",
    "industry_name": "FOR (n:Industry) REQUIRE n.name IS UNIQUE",
    "role_id": "FOR (n:Role) REQUIRE n.id IS UNIQUE",
    "project_id": "FOR (n:Project) REQUIRE n.id IS UNIQUE",
    "interviewer_id": "FOR (n:Interviewer) REQUIRE n.id IS UNIQUE",
    "persona_id": "FOR (n:InterviewerPersona) REQUIRE n.id IS UNIQUE",
    "question_id": "FOR (n:Question) REQUIRE n.id IS UNIQUE",
    "report_id": "FOR (n:Report) REQUIRE n.id IS UNIQUE",
    "tip_id": "FOR (n:Tip) REQUIRE n.id IS UNIQUE",
    "session_id": "FOR (n:Session) REQUIRE n.id IS UNIQUE",
    "research_job_id": "FOR (n:ResearchJob) REQUIRE n.id IS UNIQUE",
    # App accounts: one node per Entra account; an email belongs to one account.
    "user_id": "FOR (n:User) REQUIRE n.id IS UNIQUE",
    "user_email": "FOR (n:User) REQUIRE n.email IS UNIQUE",
    # Peer feedback on interviews, and in-app notifications.
    "feedback_request_id": "FOR (n:FeedbackRequest) REQUIRE n.id IS UNIQUE",
    "notification_id": "FOR (n:Notification) REQUIRE n.id IS UNIQUE",
    # One record per cleanup run, shown in Admin → Maintenance.
    "cleanup_run_id": "FOR (n:CleanupRun) REQUIRE n.id IS UNIQUE",
}

INDEXES = {
    # Interview history: the cleanup finds expired interviews by this.
    "session_expires_at": "CREATE INDEX session_expires_at IF NOT EXISTS FOR (s:Session) ON (s.expires_at)",
    # Similar-question search (duplicate detection, selection, borrowing).
    "question_embedding": (
        "CREATE VECTOR INDEX question_embedding IF NOT EXISTS FOR (q:Question) ON q.embedding "
        f"OPTIONS {{indexConfig: {{`vector.dimensions`: {DIMENSIONS}, `vector.similarity_function`: 'cosine'}}}}"
    ),
    # Borrowing questions from the same job at other companies.
    "role_family": "CREATE INDEX role_family IF NOT EXISTS FOR (r:Role) ON (r.family)",
    # Company search (CONTAINS on the normalized name).
    "company_name_key_text": (
        "CREATE TEXT INDEX company_name_key_text IF NOT EXISTS FOR (c:Company) ON (c.name_key)"
    ),
    # Finding running/recent research jobs and the daily limit.
    "research_job_status": "CREATE INDEX research_job_status IF NOT EXISTS FOR (j:ResearchJob) ON (j.status)",
    # "Shared with me", the bell, and deleting with an interview look these up.
    "feedback_request_reviewer": "CREATE INDEX feedback_request_reviewer IF NOT EXISTS FOR (f:FeedbackRequest) ON (f.reviewer_id)",
    "notification_user": "CREATE INDEX notification_user IF NOT EXISTS FOR (n:Notification) ON (n.user_id)",
    "notification_session": "CREATE INDEX notification_session IF NOT EXISTS FOR (n:Notification) ON (n.session_id)",
    "cleanup_run_started": "CREATE INDEX cleanup_run_started IF NOT EXISTS FOR (r:CleanupRun) ON (r.started_at)",
}

SEED_PERSONAS = Path(__file__).resolve().parents[1] / "app" / "graph" / "seed" / "personas.json"

# Existing personas are left as they are (they may have been edited in the database).
UPSERT_PERSONA = """
MERGE (p:InterviewerPersona {id: $persona.id})
ON CREATE SET p += $persona
"""


async def main() -> None:
    settings = get_settings()
    driver = AsyncGraphDatabase.driver(
        settings.neo4j_uri, auth=(settings.neo4j_user, settings.neo4j_password)
    )
    async with driver.session(database=settings.neo4j_database) as session:
        for name, body in CONSTRAINTS.items():
            await session.run(f"CREATE CONSTRAINT {name} IF NOT EXISTS {body}")
        print(f"constraints ensured: {len(CONSTRAINTS)}")

        for statement in INDEXES.values():
            await session.run(statement)
        await session.run("CALL db.awaitIndexes(120)")
        print(f"indexes ensured and online: {len(INDEXES)}")

        personas = json.loads(SEED_PERSONAS.read_text(encoding="utf-8"))
        for persona in personas:
            await session.run(UPSERT_PERSONA, persona=persona)
        print(f"interview styles present: {len(personas)}")
    await driver.close()


if __name__ == "__main__":
    asyncio.run(main())
