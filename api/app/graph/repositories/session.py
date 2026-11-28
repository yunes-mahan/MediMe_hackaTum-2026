"""Repository for Session nodes and session-fetch queries."""
from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from uuid import uuid4

from neo4j import AsyncManagedTransaction, AsyncSession

from app.schemas.language import DEFAULT_LANGUAGE, SUPPORTED_LANGUAGES, Language
from app.services.interviewer_identity import InterviewerIdentity
from app.schemas.session import (
    BorrowedFrom,
    InterviewerContext,
    QuestionOut,
    SessionEndRequest,
    SessionQuestion,
)

# ---------- Create session node ----------

CREATE_SESSION = """
CREATE (s:Session {
    id: $session_id,
    user_id: $user_id,
    language: $language,
    interviewer_name: $interviewer_name,
    interviewer_title: $interviewer_title,
    voice: $voice,
    voice_gender: $voice_gender,
    project_context: $project_context,
    skills: $skills,
    duration_minutes: $duration_minutes,
    started_at: datetime($started_at),
    // Hidden from the history and deleted after this; null = until the owner deletes it.
    expires_at: CASE WHEN $retention_days IS NULL THEN null
                     ELSE datetime($started_at) + duration({days: $retention_days}) END
})
WITH s
MATCH (r:Role {id: $role_id})
MERGE (s)-[:FOR]->(r)

WITH s
OPTIONAL MATCH (p:Project {id: $project_id})
FOREACH (_ IN CASE WHEN p IS NOT NULL THEN [1] ELSE [] END |
    MERGE (s)-[:FOCUSED_ON]->(p)
)

WITH s
OPTIONAL MATCH (iv:Interviewer {id: $interviewer_id})
FOREACH (_ IN CASE WHEN iv IS NOT NULL THEN [1] ELSE [] END |
    MERGE (s)-[:WITH_INTERVIEWER]->(iv)
)

// Freeze the questions picked for this session, in order. Same query as the
// node itself, so a session can never exist without its questions.
WITH s
UNWIND $questions AS picked
MATCH (q:Question {id: picked.id})
// asked_*: translated into the interview language for this interview only (null = as in the bank).
CREATE (s)-[:INCLUDES {
    position: picked.position, asked_text: picked.asked_text, asked_follow_ups: picked.asked_follow_ups
}]->(q)

RETURN s.id AS session_id, count(q) AS linked
"""


async def create_session(
    session: AsyncSession,
    *,
    user_id: str,
    role_id: str,
    project_id: str | None,
    interviewer_id: str | None,
    language: Language,
    question_ids: list[str],
    identity: InterviewerIdentity,
    project_context: str | None = None,
    skills: list[str] | None = None,
    duration_minutes: int | None = None,
    retention_days: int | None = None,
    asked: dict[str, tuple[str, list[str]]] | None = None,
) -> tuple[str, datetime]:
    """Create a Session node, link it to Role / Project / Interviewer and its questions."""
    session_id = str(uuid4())
    started_at = datetime.now(timezone.utc)
    params = {
        "session_id": session_id,
        "user_id": user_id,
        "started_at": started_at.isoformat(),
        "role_id": role_id,
        "project_id": project_id,
        "interviewer_id": interviewer_id,
        "language": language,
        "interviewer_name": identity.name,
        "interviewer_title": identity.title,
        "voice": identity.voice,
        "voice_gender": identity.voice_gender,
        "project_context": project_context,
        "skills": skills or [],
        "duration_minutes": duration_minutes,
        "retention_days": retention_days,
        "questions": [
            {
                "id": qid,
                "position": i + 1,
                "asked_text": (asked or {}).get(qid, (None, None))[0],
                "asked_follow_ups": (asked or {}).get(qid, (None, None))[1],
            }
            for i, qid in enumerate(question_ids)
        ],
    }

    async def _create(tx: AsyncManagedTransaction) -> None:
        result = await tx.run(CREATE_SESSION, **params)
        record = await result.single()
        linked = record["linked"] if record else 0
        if linked != len(question_ids):
            # Raising inside a managed transaction rolls the whole session back.
            raise RuntimeError(
                f"Session {session_id}: linked {linked} of {len(question_ids)} questions"
            )

    await session.execute_write(_create)
    return session_id, started_at


# ---------- Fetch questions (same Cypher we validated in Neo4j Browser) ----------

FETCH_SESSION_QUESTIONS = """
MATCH (c:Company)-[:HAS_ROLE]->(r:Role {id: $role_id})
OPTIONAL MATCH (r)-[:HAS_PROJECT]->(p:Project {id: $project_id})

MATCH (parent)-[:ASKS]->(q:Question)
// The company's own questions (asked in every role) count as the role's.
// all_projects: a project description is used to pick questions, so every
// project of the role is a candidate, not only the selected one.
// Questions merged into another as a follow-up are only kept for history.
WHERE (parent = r OR parent = p OR parent = c OR ($all_projects AND (r)-[:HAS_PROJECT]->(parent)))
  AND q.merged_into IS NULL

// Times asked = report records (every submission, merged duplicates included).
// Last seen = the newest report's interview date (or when it was reported).
OPTIONAL MATCH (q)-[:HAS_REPORT]->(report:Report)
WITH q, parent, count(report) AS total_reports,
     max(coalesce(date(report.date), date(report.created_at))) AS last_seen

OPTIONAL MATCH (q)-[by_this:ASKED_BY]->(:Interviewer {id: $interviewer_id})
WITH q, parent, total_reports, last_seen, count(by_this) AS asked_by_this_interviewer

// score = source x reported x recency x interviewer x variety
//   source:      real interview 3, contributed 2, web 1
//   reported:    1 + log2(1 + reports): more reports help, with diminishing returns
//   recency:     halves every 2 years since last seen, never below 0.25
//   interviewer: x3 if the chosen interviewer asked it
//   variety:     random x0.85-1.15, so close or tied questions vary between calls
WITH q, parent, total_reports, asked_by_this_interviewer,
     CASE coalesce(q.source, 'contributed')
         WHEN 'real_interview' THEN 3.0 WHEN 'contributed' THEN 2.0 ELSE 1.0
     END
     * (1 + log(1 + total_reports) / log(2))
     * CASE WHEN last_seen IS NULL THEN 0.5
            // 4 years = two halvings = 0.25, the floor
            WHEN duration.inDays(last_seen, date()).days >= 1461 THEN 0.25
            ELSE 0.5 ^ (duration.inDays(last_seen, date()).days / 730.5)
       END
     * CASE WHEN asked_by_this_interviewer > 0 THEN 3.0 ELSE 1.0 END
     * (0.85 + rand() * 0.3) AS score

RETURN
    q.id         AS id,
    q.text       AS text,
    q.type       AS type,
    q.difficulty AS difficulty,
    labels(parent)[0] AS source_level,
    coalesce(q.source, 'contributed') AS source,
    coalesce(q.source_urls, []) AS source_urls,
    q.image_id AS image_id,
    q.image_description AS image_description,
    q.code_snippet AS code_snippet, q.code_language AS code_language,
    coalesce(q.follow_ups, []) AS follow_ups,
    q.language AS language,
    total_reports,
    asked_by_this_interviewer
ORDER BY score DESC
LIMIT toInteger($limit)
"""


async def fetch_session_questions(
    session: AsyncSession,
    *,
    role_id: str,
    project_id: str | None,
    interviewer_id: str | None,
    limit: int,
    all_projects: bool = False,
) -> list[QuestionOut]:
    """Run the ranked question-fetch query."""
    result = await session.run(
        FETCH_SESSION_QUESTIONS,
        role_id=role_id,
        # Pass a sentinel that will never match if the caller didn't give one.
        # The OPTIONAL MATCH then returns null cleanly.
        project_id=project_id or "__none__",
        interviewer_id=interviewer_id or "__none__",
        limit=limit,
        all_projects=all_projects,
    )
    records = await result.data()
    return [QuestionOut(**row) for row in records]


# ---------- Borrow when a role has too few ----------

# 1. Other roles at the SAME company: everything from the same job family (e.g.
# "Senior Data Engineer" for "Data Engineer"); from other jobs only behavioural
# questions (incl. "why this company?"), since their technical ones don't fit.
FETCH_SAME_COMPANY = """
MATCH (c:Company)-[:HAS_ROLE]->(r:Role {id: $role_id})
MATCH (c)-[:HAS_ROLE]->(other:Role)
WHERE other <> r
WITH r, c, other, r.family IS NOT NULL AND other.family = r.family AS same_family
CALL (other) {
    MATCH (other)-[:ASKS]->(q:Question) RETURN q
    UNION
    MATCH (other)-[:HAS_PROJECT]->(:Project)-[:ASKS]->(q:Question) RETURN q
}
WITH q, c, other, same_family
WHERE (same_family OR q.type = 'behavioral') AND q.merged_into IS NULL
OPTIONAL MATCH (q)-[:HAS_REPORT]->(rep:Report)
WITH q, c, other, same_family, count(rep) AS total_reports,
     CASE coalesce(q.source, 'contributed')
         WHEN 'real_interview' THEN 0 WHEN 'contributed' THEN 1 ELSE 2
     END AS source_rank
RETURN q.id AS id, q.text AS text, q.type AS type, q.difficulty AS difficulty,
       coalesce(q.source, 'contributed') AS source,
       coalesce(q.source_urls, []) AS source_urls,
       q.image_id AS image_id, q.image_description AS image_description,
       q.code_snippet AS code_snippet, q.code_language AS code_language,
       coalesce(q.follow_ups, []) AS follow_ups, q.language AS language,
       total_reports, q.embedding AS embedding,
       c.name AS from_company, other.title AS from_role
ORDER BY same_family DESC, source_rank ASC, total_reports DESC, rand()
LIMIT toInteger($pool)
"""

# 2. Same job family at OTHER companies.

# Same family at OTHER companies, same industry first, then provenance, then
# how often asked. Retrieved, never generated.
FETCH_BORROWED = """
MATCH (c:Company)-[:HAS_ROLE]->(r:Role {id: $role_id})
WHERE r.family IS NOT NULL
OPTIONAL MATCH (ind:Industry)-[:HAS_COMPANY]->(c)
MATCH (oc:Company)-[:HAS_ROLE]->(other:Role {family: r.family})
WHERE oc <> c
OPTIONAL MATCH (oind:Industry)-[:HAS_COMPANY]->(oc)
WITH other, oc, ind IS NOT NULL AND oind = ind AS same_industry
CALL (other) {
    MATCH (other)-[:ASKS]->(q:Question) RETURN q
    UNION
    MATCH (other)-[:HAS_PROJECT]->(:Project)-[:ASKS]->(q:Question) RETURN q
}
// Only questions that make sense elsewhere: generic ones anywhere, industry
// ones within the same industry, company-specific (or unlabelled) never.
WITH q, other, oc, same_industry
WHERE (q.borrow_scope = 'generic' OR (q.borrow_scope = 'industry' AND same_industry))
  AND q.merged_into IS NULL
OPTIONAL MATCH (q)-[:HAS_REPORT]->(rep:Report)
WITH q, other, oc, same_industry, count(rep) AS total_reports,
     CASE coalesce(q.source, 'contributed')
         WHEN 'real_interview' THEN 0 WHEN 'contributed' THEN 1 ELSE 2
     END AS source_rank
RETURN q.id AS id, q.text AS text, q.type AS type, q.difficulty AS difficulty,
       coalesce(q.source, 'contributed') AS source,
       coalesce(q.source_urls, []) AS source_urls,
       q.image_id AS image_id, q.image_description AS image_description,
       q.code_snippet AS code_snippet, q.code_language AS code_language,
       coalesce(q.follow_ups, []) AS follow_ups, q.language AS language,
       total_reports, q.embedding AS embedding,
       oc.name AS from_company, other.title AS from_role
ORDER BY same_industry DESC, source_rank ASC, total_reports DESC
LIMIT toInteger($pool)
"""

OWN_EMBEDDINGS = """
UNWIND $ids AS id
MATCH (q:Question {id: id}) WHERE q.embedding IS NOT NULL
RETURN q.embedding AS embedding
"""

# Plain cosine above which a borrowed question counts as one we already have.
BORROW_DUPLICATE_COSINE = 0.85


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return dot / norm if norm else 0.0


async def fetch_questions_with_fallback(
    session: AsyncSession,
    *,
    role_id: str,
    project_id: str | None,
    interviewer_id: str | None,
    limit: int,
    all_projects: bool = False,
) -> list[QuestionOut]:
    """The role's own ranked questions; if fewer than `limit`, top up (labelled) from
    other roles at the same company, then from the same job family elsewhere."""
    own = await fetch_session_questions(
        session,
        role_id=role_id,
        project_id=project_id,
        interviewer_id=interviewer_id,
        limit=limit,
        all_projects=all_projects,
    )
    if len(own) >= limit:
        return own

    candidates = []
    for query in (FETCH_SAME_COMPANY, FETCH_BORROWED):
        result = await session.run(query, role_id=role_id, pool=limit * 5)
        candidates.extend(await result.data())
    if not candidates:
        return own

    taken = [
        r["embedding"]
        for r in await (await session.run(OWN_EMBEDDINGS, ids=[q.id for q in own])).data()
    ]
    out = list(own)
    seen_ids = {q.id for q in own}
    for c in candidates:
        if len(out) >= limit:
            break
        vector = c.pop("embedding")
        if c["id"] in seen_ids:
            continue
        # The same question often exists at several companies; take it once.
        if vector is not None and any(_cosine(vector, t) >= BORROW_DUPLICATE_COSINE for t in taken):
            continue
        out.append(
            QuestionOut(
                **{k: v for k, v in c.items() if k not in ("from_company", "from_role")},
                source_level="Role",
                asked_by_this_interviewer=0,
                borrowed_from=BorrowedFrom(company=c["from_company"], role_title=c["from_role"]),
            )
        )
        seen_ids.add(c["id"])
        if vector is not None:
            taken.append(vector)
    return out


async def question_embeddings(session: AsyncSession, ids: list[str]) -> dict[str, list[float]]:
    result = await session.run(
        """UNWIND $ids AS id MATCH (q:Question {id: id}) WHERE q.embedding IS NOT NULL
           RETURN q.id AS id, q.embedding AS embedding""",
        ids=ids,
    )
    return {r["id"]: r["embedding"] for r in await result.data()}


# ---------- Fetch interviewer context (for the system prompt) ----------

FETCH_INTERVIEWER_CONTEXT = """
MATCH (iv:Interviewer {id: $interviewer_id})
OPTIONAL MATCH (iv)-[:HAS_STYLE]->(persona:InterviewerPersona)
RETURN
    iv.id    AS id,
    iv.name  AS name,
    iv.title AS title,
    iv.notes AS notes,
    iv.voice AS voice,
    persona.name AS persona_name,
    persona.system_prompt AS persona_system_prompt
"""


async def fetch_interviewer_context(
    session: AsyncSession, interviewer_id: str
) -> InterviewerContext | None:
    """Return the interviewer + their linked persona, or None if not found."""
    result = await session.run(
        FETCH_INTERVIEWER_CONTEXT, interviewer_id=interviewer_id
    )
    record = await result.single()
    if record is None:
        return None
    return InterviewerContext(**record.data())
LOAD_SESSION_CONTEXT = """
MATCH (s:Session {id: $session_id})-[:FOR]->(r:Role)<-[:HAS_ROLE]-(c:Company)
OPTIONAL MATCH (ind:Industry)-[:HAS_COMPANY]->(c)
OPTIONAL MATCH (s)-[:FOCUSED_ON]->(p:Project)
OPTIONAL MATCH (s)-[:WITH_INTERVIEWER]->(iv:Interviewer)
OPTIONAL MATCH (iv)-[:HAS_STYLE]->(persona:InterviewerPersona)
RETURN
    s.language AS language,
    c.name AS company_name,
    ind.name AS company_industry,
    c.hq AS company_hq,
    c.website AS company_website,
    r.id AS role_id,
    r.title AS role_title,
    p.id AS project_id,
    p.name AS project_name,
    p.tech_stack AS project_tech_stack,
    iv.id AS interviewer_id,
    iv.name AS interviewer_name,
    iv.title AS interviewer_title,
    iv.notes AS interviewer_notes,
    iv.voice AS interviewer_voice,
    persona.name AS persona_name,
    persona.system_prompt AS persona_system_prompt,
    r.id AS session_role_id,
    s.interviewer_name AS identity_name,
    s.interviewer_title AS identity_title,
    s.voice AS identity_voice,
    s.voice_gender AS identity_voice_gender,
    s.ended_at IS NOT NULL AS ended,
    s.project_context AS project_context,
    coalesce(s.skills, []) AS skills,
    s.duration_minutes AS duration_minutes,
    p.name AS focused_project
"""


async def load_session_context(
    session: AsyncSession, session_id: str
) -> dict | None:
    """Load everything needed to resume a session (company, role, questions, interviewer)."""
    result = await session.run(LOAD_SESSION_CONTEXT, session_id=session_id)
    record = await result.single()
    if record is None:
        return None

    data = record.data()
    interviewer = None
    if data["interviewer_id"]:
        interviewer = InterviewerContext(
            id=data["interviewer_id"],
            name=data["interviewer_name"],
            title=data["interviewer_title"],
            notes=data["interviewer_notes"],
            persona_name=data["persona_name"],
            persona_system_prompt=data["persona_system_prompt"],
            voice=data["interviewer_voice"],
        )

    questions = await fetch_questions_for_session(session, session_id)

    # Sessions created before languages existed have no language; fall back.
    language = (
        data["language"]
        if data["language"] in SUPPORTED_LANGUAGES
        else DEFAULT_LANGUAGE
    )

    # Sessions created before identities existed: neutral fallback.
    identity = {
        "name": data["identity_name"] or (interviewer.name if interviewer else "Interviewer"),
        "title": data["identity_title"] or "Hiring Manager",
        "voice": data["identity_voice"] or "verse",
        "voice_gender": data["identity_voice_gender"] or "male",
    }

    return {
        "identity": identity,
        "role_id": data["session_role_id"],
        "ended": data["ended"],
        "project_context": data["project_context"],
        "skills": data["skills"],
        # None: older sessions with a fixed number of questions, no time limit.
        "duration_minutes": data["duration_minutes"],
        "language": language,
        "company_name": data["company_name"],
        "company_industry": data["company_industry"],
        "company_hq": data["company_hq"],
        "company_website": data["company_website"],
        "role_title": data["role_title"],
        "project_name": data["project_name"],
        "project_tech_stack": data["project_tech_stack"] or [],
        "interviewer": interviewer,
        "questions": questions,
    }

# ---------- Questions frozen on a session ----------

FETCH_QUESTIONS_FOR_SESSION = """
MATCH (s:Session {id: $session_id})-[inc:INCLUDES]->(q:Question)
// As asked: the translation made for this interview, if any.
RETURN q.id AS id, coalesce(inc.asked_text, q.text) AS text, q.type AS type, inc.position AS position,
       q.image_id AS image_id, q.image_description AS image_description,
       q.code_snippet AS code_snippet, q.code_language AS code_language,
       coalesce(inc.asked_follow_ups, q.follow_ups, []) AS follow_ups,
       CASE WHEN inc.asked_text IS NOT NULL AND inc.asked_text <> q.text THEN q.text END AS original_text
ORDER BY inc.position
"""


async def fetch_questions_for_session(
    session: AsyncSession, session_id: str
) -> list[SessionQuestion]:
    """Return the questions picked when the session started, in interview order."""
    result = await session.run(FETCH_QUESTIONS_FOR_SESSION, session_id=session_id)
    records = await result.data()
    return [SessionQuestion(**row) for row in records]


# ---------- End session (save transcript) ----------

# Bump when the stored transcript shape changes, so readers can migrate old data.
TRANSCRIPT_VERSION = 1

END_SESSION = """
MATCH (s:Session {id: $session_id, user_id: $user_id})
// Take the node's write lock before reading ended_at, so two concurrent
// end calls are serialised and only the first one writes.
SET s._end_lock = true
REMOVE s._end_lock
WITH s, s.ended_at IS NOT NULL AS already_ended
FOREACH (_ IN CASE WHEN already_ended THEN [] ELSE [1] END |
    SET s.ended_at = datetime($ended_at),
        s.end_reason = $end_reason,
        s.duration_ms = $duration_ms,
        s.transcript_json = $transcript_json,
        s.transcript_version = $transcript_version
)
RETURN s.ended_at AS ended_at, s.end_reason AS end_reason, already_ended
"""


async def end_session(
    session: AsyncSession,
    *,
    session_id: str,
    user_id: str,
    body: SessionEndRequest,
) -> dict | None:
    """Store the transcript once. Returns None if the session doesn't exist for this user."""
    params = {
        "session_id": session_id,
        "user_id": user_id,
        "ended_at": datetime.now(timezone.utc).isoformat(),
        "end_reason": body.end_reason,
        "duration_ms": body.duration_ms,
        # Neo4j properties can't hold nested maps; the transcript is read as a whole.
        "transcript_json": json.dumps(
            [line.model_dump() for line in body.transcript], ensure_ascii=False
        ),
        "transcript_version": TRANSCRIPT_VERSION,
    }

    async def _end(tx: AsyncManagedTransaction) -> dict | None:
        result = await tx.run(END_SESSION, **params)
        record = await result.single()
        if record is None:
            return None
        return {
            "ended_at": record["ended_at"].to_native(),
            "end_reason": record["end_reason"],
            "already_ended": record["already_ended"],
        }

    return await session.execute_write(_end)


# ---------- Feedback ----------

FEEDBACK_VERSION = 1

LOAD_FOR_FEEDBACK = """
MATCH (s:Session {id: $session_id, user_id: $user_id})
RETURN s.transcript_json AS transcript_json,
       s.feedback_json   AS feedback_json,
       s.language        AS language
"""


async def load_for_feedback(
    session: AsyncSession, *, session_id: str, user_id: str
) -> dict | None:
    """Saved transcript + feedback (either may be None). None if not this user's session."""
    result = await session.run(LOAD_FOR_FEEDBACK, session_id=session_id, user_id=user_id)
    record = await result.single()
    return record.data() if record else None


SAVE_FEEDBACK = """
MATCH (s:Session {id: $session_id, user_id: $user_id})
// Lock first so concurrent requests are serialised; the first write wins.
SET s._feedback_lock = true
REMOVE s._feedback_lock
WITH s, s.feedback_json IS NOT NULL AS already_saved
FOREACH (_ IN CASE WHEN already_saved THEN [] ELSE [1] END |
    SET s.feedback_json = $feedback_json,
        s.feedback_version = $feedback_version
)
RETURN s.feedback_json AS feedback_json, already_saved
"""

# Per-question scores on the INCLUDES link, so the graph can answer
# "which questions do candidates struggle with" without parsing JSON.
SAVE_QUESTION_SCORES = """
MATCH (s:Session {id: $session_id})
UNWIND $scores AS sc
MATCH (s)-[inc:INCLUDES]->(:Question {id: sc.question_id})
SET inc.asked = sc.asked,
    inc.relevance = sc.relevance,
    inc.quality = sc.quality
"""


async def save_feedback(
    session: AsyncSession,
    *,
    session_id: str,
    user_id: str,
    feedback_json: str,
    scores: list[dict],
) -> str | None:
    """Store feedback once and return whatever is stored (ours or an earlier one)."""

    async def _save(tx: AsyncManagedTransaction) -> str | None:
        result = await tx.run(
            SAVE_FEEDBACK,
            session_id=session_id,
            user_id=user_id,
            feedback_json=feedback_json,
            feedback_version=FEEDBACK_VERSION,
        )
        record = await result.single()
        if record is None:
            return None
        if not record["already_saved"]:
            await tx.run(SAVE_QUESTION_SCORES, session_id=session_id, scores=scores)
        return record["feedback_json"]

    return await session.execute_write(_save)
