"""Prepare the Neo4j database for the app. Idempotent; runs on every compose start.

Creates every uniqueness constraint and index the app relies on, removes what
is left from the interview app this was copied from, and seeds the patient
cases (specialties, communication tasks, cases: app/graph/seed/). Existing
cases are kept unless their seed_version went up; --reset-cases reloads every
seed case (overwrites edits made in the app).

Run in the api container:
    python -m scripts.setup_schema [--reset-cases]
"""
from __future__ import annotations

import argparse
import asyncio

from neo4j import AsyncGraphDatabase

from app.config import get_settings
from app.graph.repositories import videos as videos_repo
from app.graph.seed.cases_loader import seed_all

# Uniqueness: also what the id lookups rely on.
CONSTRAINTS = {
    "session_id": "FOR (n:Session) REQUIRE n.id IS UNIQUE",
    "user_id": "FOR (n:User) REQUIRE n.id IS UNIQUE",
    "user_email": "FOR (n:User) REQUIRE n.email IS UNIQUE",
    "specialty_key": "FOR (n:Specialty) REQUIRE n.key IS UNIQUE",
    "task_key": "FOR (n:CommunicationTask) REQUIRE n.key IS UNIQUE",
    "case_id": "FOR (n:PatientCase) REQUIRE n.id IS UNIQUE",
    "checklist_item_id": "FOR (n:ChecklistItem) REQUIRE n.id IS UNIQUE",
    "language_code": "FOR (n:Language) REQUIRE n.code IS UNIQUE",
    "practice_scenario_id": "FOR (n:PracticeScenario) REQUIRE n.id IS UNIQUE",
    "practice_attempt_id": "FOR (n:PracticeAttempt) REQUIRE n.id IS UNIQUE",
    # Shares with tutors, and in-app notifications.
    "feedback_request_id": "FOR (n:FeedbackRequest) REQUIRE n.id IS UNIQUE",
    "notification_id": "FOR (n:Notification) REQUIRE n.id IS UNIQUE",
    "video_id": "FOR (n:Video) REQUIRE n.id IS UNIQUE",
    "activity_entry_id": "FOR (n:ActivityEntry) REQUIRE n.id IS UNIQUE",
    # One record per cleanup run, shown in Admin → Maintenance.
    "cleanup_run_id": "FOR (n:CleanupRun) REQUIRE n.id IS UNIQUE",
}

INDEXES = {
    # The cleanup finds expired conversations by this.
    "session_expires_at": "CREATE INDEX session_expires_at IF NOT EXISTS FOR (s:Session) ON (s.expires_at)",
    # A student's conversations.
    "session_user": "CREATE INDEX session_user IF NOT EXISTS FOR (s:Session) ON (s.user_id)",
    "practice_attempt_user": "CREATE INDEX practice_attempt_user IF NOT EXISTS FOR (a:PracticeAttempt) ON (a.user_id)",
    # Reviews, the bell, and deleting with a conversation look these up.
    "feedback_request_reviewer": "CREATE INDEX feedback_request_reviewer IF NOT EXISTS FOR (f:FeedbackRequest) ON (f.reviewer_id)",
    "notification_user": "CREATE INDEX notification_user IF NOT EXISTS FOR (n:Notification) ON (n.user_id)",
    "notification_session": "CREATE INDEX notification_session IF NOT EXISTS FOR (n:Notification) ON (n.session_id)",
    "cleanup_run_started": "CREATE INDEX cleanup_run_started IF NOT EXISTS FOR (r:CleanupRun) ON (r.started_at)",
}

# Left from the interview app: constraints and indexes to drop, labels to delete.
OLD_CONSTRAINTS = [
    "company_name", "company_name_key", "industry_name", "role_id", "project_id", "interviewer_id",
    "persona_id", "question_id", "report_id", "tip_id", "research_job_id",
]
OLD_INDEXES = ["question_embedding", "role_family", "company_name_key_text", "research_job_status"]
OLD_LABELS = [
    "Company", "Industry", "Role", "Project", "Interviewer", "InterviewerPersona", "Question", "Report",
    "Tip", "ResearchJob", "Skill", "RoleFamily", "GoodToKnow",
]

# Interview sessions (no kind) with their feedback requests and notifications.
DELETE_INTERVIEW_SESSIONS = """
MATCH (s:Session) WHERE s.kind IS NULL OR s.kind <> 'patient'
WITH s LIMIT 5000
OPTIONAL MATCH (s)-[:HAS_FEEDBACK_REQUEST]->(fr:FeedbackRequest)
OPTIONAL MATCH (n:Notification {session_id: s.id})
DETACH DELETE fr, n, s
RETURN count(DISTINCT s) AS n
"""

RETIRE_DEV_USER = """
MATCH (u:User {id: 'dev-user'}) WHERE u.password_hash IS NULL AND u.status <> 'removed'
SET u.status = 'removed', u.email = null, u.name = null, u.removed_at = datetime()
RETURN count(u) AS n
"""


# Tip videos from YouTube, oldest first (the Tips page lists the newest first).
TIP_VIDEOS = [
    ("S4wWClQhZaA", "Communication Skills: A Patient-Centered Approach",
     "Western Michigan University Homer Stryker M.D. School of Medicine"),
    ("OnaVsSGD7n4", "Strategies for Better Doctor-Patient Communication", "Chapman University"),
    ("BZfOYvPmcjo", "Clinical communication skills: communication with child patients (version 1)",
     "University of Nottingham"),
    ("I7QiPXqL9pY", "Clinical communication skills: communication with child patients (version 2)",
     "University of Nottingham"),
    ("Cg4BbnkBavQ", "Clinical communication skills: verbal communication", "University of Nottingham"),
    ("XhOXzf3CrEU", "Communication Skills in Clinical Practice, Part 2: Dealing with Feelings (Dr Robert Buckman)",
     "HEAT Inc., Health Education & Training"),
]

async def remove_interview_data(session) -> int:
    """Drops what the interview app left; returns how many nodes went."""
    for name in OLD_CONSTRAINTS:
        await session.run(f"DROP CONSTRAINT {name} IF EXISTS")
    for name in OLD_INDEXES:
        await session.run(f"DROP INDEX {name} IF EXISTS")
    removed = 0
    for label in OLD_LABELS:
        while True:
            record = await (
                await session.run(f"MATCH (n:`{label}`) WITH n LIMIT 5000 DETACH DELETE n RETURN count(*) AS n")
            ).single()
            removed += record["n"]
            if record["n"] < 5000:
                break
    while True:
        record = await (await session.run(DELETE_INTERVIEW_SESSIONS)).single()
        removed += record["n"]
        if record["n"] < 5000:
            break
    # Per-company permission grants and video links to companies are gone with the companies.
    await session.run("MATCH (e:ActivityEntry) WHERE e.company IS NOT NULL REMOVE e.company")
    return removed


async def main(reset_cases: bool = False) -> None:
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

        if removed := await remove_interview_data(session):
            print(f"interview data removed: {removed} nodes")

        # The temporary development user (before local accounts) cannot sign in;
        # retired like a removed account so it never counts as an admin.
        retired = await (await session.run(RETIRE_DEV_USER)).single()
        if retired and retired["n"]:
            print("development user retired")

        # Tip videos (YouTube), each added once; admins may remove them or feature another.
        for youtube_id, title, source in TIP_VIDEOS:
            if await videos_repo.ensure_youtube_seed(
                session, video_id=f"seed-youtube-{youtube_id}", youtube_id=youtube_id,
                title=title, description=f"{source} (YouTube)",
            ):
                print(f"tip video added: {title}")

        counts = await seed_all(session, force_cases=reset_cases)
        print(
            f"patient cases: {counts['created']} created, {counts['updated']} updated, {counts['kept']} kept "
            f"({counts['specialties']} specialties, {counts['tasks']} communication tasks, {counts['media']} media files)"
        )
    await driver.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Prepare the Neo4j database")
    parser.add_argument("--reset-cases", action="store_true", help="reload every seed case, overwriting app edits")
    asyncio.run(main(parser.parse_args().reset_cases))
