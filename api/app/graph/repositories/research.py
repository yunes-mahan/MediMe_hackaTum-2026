"""Web research jobs and the unverified questions they find.

(:ResearchJob {id, status, ...})-[:FOR]->(:Role)
(:ResearchJob)-[:FOUND]->(:Question {source: 'web', verified: false, source_urls, ...})
"""
from __future__ import annotations

from uuid import uuid4

from neo4j import AsyncManagedTransaction, AsyncSession

from app.graph.keys import skill_key
from app.graph.repositories.contribute import PreparedQuestion, add_questions

# One run per role per day keeps cost bounded and results stable.
COOLDOWN_HOURS = 24
DAILY_LIMIT = 20

class ResearchRefused(Exception):
    """A job can't start now; the message is safe to show to the user."""


class RoleNotFound(Exception):
    pass


# Read the role's search state under a lock, so two concurrent requests can't
# both start a job; the decision is made in Python, then the job is created.
JOB_STATE = """
MATCH (r:Role {id: $role_id})<-[:HAS_ROLE]-(c:Company)
SET r._research_lock = true
REMOVE r._research_lock
WITH r
OPTIONAL MATCH (running:ResearchJob {status: 'running'})-[:FOR]->(r)
OPTIONAL MATCH (recent:ResearchJob {status: 'done'})-[:FOR]->(r)
  WHERE recent.finished_at > datetime() - duration({hours: $cooldown_hours})
WITH r, running, recent ORDER BY recent.finished_at DESC
WITH r, head(collect(running)) AS running, head(collect(recent)) AS recent
CALL {
    MATCH (today:ResearchJob) WHERE today.created_at > datetime() - duration({hours: 24})
    RETURN count(today) AS today_count
}
RETURN running.id AS running_id, recent.id AS recent_id,
       recent.industry AS recent_industry, coalesce(recent.technologies, []) AS recent_technologies,
       today_count
"""

CREATE_JOB = """
MATCH (r:Role {id: $role_id})
CREATE (:ResearchJob {
    id: $job_id, status: 'running', role_id: r.id, found: 0, saved: 0,
    created_by: $user_id, created_at: datetime(), started_at: datetime()
})-[:FOR]->(r)
"""


def _has_new_information(record, industry: str | None, technologies: list[str]) -> bool:
    """Since the recent search: a (different) industry, or a technology it didn't use.

    Removing information is not a reason to search again; adding it is.
    """
    old_industry = (record["recent_industry"] or "").casefold()
    if industry and industry.casefold() != old_industry:
        return True
    used = {skill_key(t) for t in record["recent_technologies"]}
    return any(skill_key(t) not in used for t in technologies)


async def start_job(
    session: AsyncSession, *, role_id: str, user_id: str
) -> tuple[str, bool]:
    """Create a running job, or join the one already running for this role.

    Returns (job_id, created). Within the cooldown a new search is only allowed
    when the role gained information the last search didn't have (industry or
    technologies). Refuses past the daily limit.
    """
    job_id = f"research-{uuid4().hex[:12]}"
    context = await role_context(session, role_id)  # raises RoleNotFound

    async def _start(tx: AsyncManagedTransaction) -> tuple[str, bool]:
        record = await (
            await tx.run(JOB_STATE, role_id=role_id, cooldown_hours=COOLDOWN_HOURS)
        ).single()
        if record is None:
            raise RoleNotFound(role_id)
        if record["running_id"]:
            return record["running_id"], False  # join the job already in progress
        if record["recent_id"] and not _has_new_information(
            record, context["industry"], context["technologies"]
        ):
            raise ResearchRefused(
                f"The web was already searched for this role in the last {COOLDOWN_HOURS} hours. "
                "Add the company's industry or the role's technologies to search again sooner."
            )
        if record["today_count"] >= DAILY_LIMIT:
            raise ResearchRefused("The daily limit for web searches is reached. Try again tomorrow.")
        await tx.run(CREATE_JOB, role_id=role_id, job_id=job_id, user_id=user_id)
        return job_id, True

    return await session.execute_write(_start)


# Only generic, shared information goes into web research: the search runs
# outside the EU compliance boundary. Technologies come from the role's shared
# skills and its projects' tech stacks; project names, notes and client names
# are deliberately NOT read here.
ROLE_CONTEXT = """
MATCH (c:Company)-[:HAS_ROLE]->(r:Role {id: $role_id})
OPTIONAL MATCH (ind:Industry)-[:HAS_COMPANY]->(c)
OPTIONAL MATCH (r)-[:ASKS]->(q:Question)
OPTIONAL MATCH (r)-[:HAS_PROJECT]->(p:Project)
OPTIONAL MATCH (p)-[:ASKS]->(pq:Question)
WITH c, ind, r,
     collect(DISTINCT q.text) + collect(DISTINCT pq.text) AS texts,
     coalesce(r.skills, []) + reduce(acc = [], ts IN collect(DISTINCT p.tech_stack) | acc + coalesce(ts, [])) AS tech
RETURN c.name AS company, ind.name AS industry, r.title AS role_title,
       r.seniority AS seniority,
       [t IN texts WHERE t IS NOT NULL] AS existing,
       tech AS technologies
"""

MAX_TECHNOLOGIES = 15


async def role_context(session: AsyncSession, role_id: str) -> dict:
    record = await (await session.run(ROLE_CONTEXT, role_id=role_id)).single()
    if record is None:
        raise RoleNotFound(role_id)
    data = record.data()
    unique: dict[str, str] = {}
    for tech in data["technologies"]:
        name = " ".join(str(tech).split())
        if name:
            unique.setdefault(skill_key(name), name)
    data["technologies"] = list(unique.values())[:MAX_TECHNOLOGIES]
    return data


FINISH_JOB = """
MATCH (j:ResearchJob {id: $job_id})
SET j.status = 'done', j.finished_at = datetime(), j.found = $found,
    j.saved = $saved, j.merged = $merged, j.technologies = $technologies, j.industry = $industry,
    j.pages = $pages,
    j.dropped_generic = $dropped.generic, j.dropped_other_role = $dropped.other_role,
    j.dropped_unverified_source = $dropped.unverified_source,
    j.dropped_low_confidence = $dropped.low_confidence
WITH j
UNWIND $question_ids AS qid
MATCH (q:Question {id: qid})
MERGE (j)-[:FOUND]->(q)
"""


async def save_results(
    session: AsyncSession,
    *,
    job_id: str,
    role_id: str,
    user_id: str,
    items: list[PreparedQuestion],
    found: int,
    technologies: list[str] | None = None,
    industry: str | None = None,
    pages: int = 0,
    dropped: dict[str, int] | None = None,
) -> tuple[int, int]:
    """Save web questions through the shared write path and close the job.

    Returns (new questions, merged into existing ones as extra reports).
    """

    async def _save(tx: AsyncManagedTransaction) -> tuple[int, int]:
        # Stopped by the user while searching: save nothing.
        status = await (
            await tx.run("MATCH (j:ResearchJob {id: $id}) RETURN j.status AS s", id=job_id)
        ).single()
        if status is None or status["s"] != "running":
            return 0, 0
        created, merged = await add_questions(
            tx,
            parent_id=role_id,
            role_id=role_id,
            items=items,
            user_id=user_id,
            created_via="web_research",
        )
        await tx.run(
            FINISH_JOB,
            job_id=job_id,
            found=found,
            saved=len(created),
            merged=len(merged),
            technologies=technologies or [],
            industry=industry,
            pages=pages,
            dropped={
                k: (dropped or {}).get(k, 0)
                for k in ("generic", "other_role", "unverified_source", "low_confidence")
            },
            question_ids=[q.id for q in created] + [m.id for m in merged],
        )
        return len(created), len(merged)

    return await session.execute_write(_save)


async def fail_job(session: AsyncSession, job_id: str, error: str) -> None:
    await session.run(
        """MATCH (j:ResearchJob {id: $job_id}) WHERE j.status = 'running'
           SET j.status = 'failed', j.finished_at = datetime(), j.error = $error""",
        job_id=job_id,
        error=error[:500],
    )


async def fail_interrupted_jobs(session: AsyncSession) -> int:
    """On startup: jobs still 'running' were cut off by a restart."""
    result = await session.run(
        """MATCH (j:ResearchJob {status: 'running'})
           SET j.status = 'failed', j.finished_at = datetime(),
               j.error = 'Interrupted by a server restart'
           RETURN count(j) AS n"""
    )
    return (await result.single())["n"]


GET_JOB = """
MATCH (j:ResearchJob {id: $job_id})-[:FOR]->(r:Role)<-[:HAS_ROLE]-(c:Company)
RETURN j.id AS id, j.status AS status, j.found AS found, j.saved AS saved,
       coalesce(j.merged, 0) AS merged, coalesce(j.pages, 0) AS pages,
       {generic: coalesce(j.dropped_generic, 0), other_role: coalesce(j.dropped_other_role, 0),
        unverified_source: coalesce(j.dropped_unverified_source, 0),
        low_confidence: coalesce(j.dropped_low_confidence, 0)} AS dropped,
       j.created_by AS created_by,
       j.error AS error, j.created_at AS created_at, j.finished_at AS finished_at,
       r.id AS role_id, r.title AS role_title, c.name AS company
"""


async def get_job(session: AsyncSession, job_id: str) -> dict | None:
    record = await (await session.run(GET_JOB, job_id=job_id)).single()
    if record is None:
        return None
    data = record.data()
    for k in ("created_at", "finished_at"):
        if data[k] is not None:
            data[k] = data[k].to_native()
    return data



async def cancel_job(session: AsyncSession, job_id: str, user_id: str) -> bool:
    """Stop a running job started by this user. The search call itself finishes in
    the background, but nothing is saved and the 24h limit is not used up."""
    result = await session.run(
        """MATCH (j:ResearchJob {id: $job_id, created_by: $user_id}) WHERE j.status = 'running'
           SET j.status = 'cancelled', j.finished_at = datetime()
           RETURN count(j) AS n""",
        job_id=job_id,
        user_id=user_id,
    )
    return (await result.single())["n"] == 1
