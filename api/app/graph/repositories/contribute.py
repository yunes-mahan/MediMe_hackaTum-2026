"""Create catalog entities from contributions.

Rules (shared with the future import script):
- ids come from app.graph.keys
- duplicates are detected case- and whitespace-insensitively within the parent,
  and are never overwritten: the existing item is reused or reported instead
- everything created carries created_by / created_at / created_via

The `_ensure_*` / `_add_*` helpers run inside a caller's transaction, so a
bundle (company + role + questions) is saved all-or-nothing.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from uuid import uuid4

from neo4j import AsyncManagedTransaction, AsyncSession
from neo4j.exceptions import ConstraintError

from app.graph import keys
from app.schemas.contribute import MAX_FOLLOW_UPS
from app.schemas.contribute import (
    BundleIn,
    BundleResult,
    RoleGroupResult,
    CompanyIn,
    EntityRef,
    InterviewerIn,
    MergedRef,
    ProjectIn,
    QuestionDraft,
    QuestionIn,
    ResolvedRef,
    RoleIn,
)
from app.services.embeddings import embedding_model


class NotFound(Exception):
    def __init__(self, what: str):
        super().__init__(f"{what} not found")


class Invalid(Exception):
    """Input is well-formed but inconsistent with the graph (e.g. wrong parent)."""


class AlreadyExists(Exception):
    def __init__(self, existing: EntityRef):
        super().__init__(f"{existing.kind} '{existing.name}' already exists")
        self.existing = existing


def _audit(user_id: str) -> dict:
    return {"created_by": user_id, "created_via": "contribution"}


def _find_same(rows: list[dict], name_field: str, value: str) -> dict | None:
    target = keys.normalize(value)
    return next((r for r in rows if r.get("id") and keys.normalize(r[name_field]) == target), None)


async def _free_id(tx: AsyncManagedTransaction, label: str, base: str) -> str:
    """`base`, or `base-2`, `base-3`… if a renamed item still holds the id derived
    from its old name (ids never change on rename)."""
    taken = {
        r["id"]
        for r in await (
            await tx.run(
                f"MATCH (n:{label}) WHERE n.id = $base OR n.id STARTS WITH $prefix RETURN n.id AS id",
                base=base, prefix=f"{base}-",
            )
        ).data()
    }
    if base not in taken:
        return base
    n = 2
    while f"{base}-{n}" in taken:
        n += 1
    return f"{base}-{n}"


async def _write_retrying(session: AsyncSession, fn):
    """A uniqueness race means someone created the same item meanwhile.
    Retrying once makes the `_ensure_*` lookups find and reuse it."""
    try:
        return await session.execute_write(fn)
    except ConstraintError:
        return await session.execute_write(fn)


# ---------- Company ----------

FIND_COMPANY = "MATCH (c:Company {name_key: $k}) RETURN c.name AS name"

CREATE_COMPANY = """
CREATE (c:Company {
    name: $name, name_key: $name_key, website: $website, hq: $hq, language: $language,
    created_by: $created_by, created_via: $created_via, created_at: datetime()
})
WITH c
// Reuse an existing industry regardless of capitalisation.
OPTIONAL MATCH (existing:Industry) WHERE toLower(existing.name) = toLower($industry)
WITH c, existing
FOREACH (_ IN CASE WHEN $industry IS NOT NULL AND existing IS NULL THEN [1] ELSE [] END |
    MERGE (new:Industry {name: $industry})
    MERGE (new)-[:HAS_COMPANY]->(c)
)
FOREACH (_ IN CASE WHEN existing IS NOT NULL THEN [1] ELSE [] END |
    MERGE (existing)-[:HAS_COMPANY]->(c)
)
"""


async def _find_company(tx: AsyncManagedTransaction, name: str) -> str | None:
    record = await (await tx.run(FIND_COMPANY, k=keys.normalize(name))).single()
    return record["name"] if record else None


async def _ensure_company(
    tx: AsyncManagedTransaction, body: CompanyIn, user_id: str
) -> ResolvedRef:
    if existing := await _find_company(tx, body.name):
        return ResolvedRef(kind="company", id=existing, name=existing, created=False)
    await tx.run(
        CREATE_COMPANY,
        name=body.name,
        name_key=keys.normalize(body.name),
        website=str(body.website) if body.website else None,
        hq=body.hq,
        language=body.language,
        industry=body.industry,
        **_audit(user_id),
    )
    return ResolvedRef(kind="company", id=body.name, name=body.name, created=True)


# ---------- Role ----------

LIST_COMPANY_ROLES = """
MATCH (c:Company {name_key: $company_key})
OPTIONAL MATCH (c)-[:HAS_ROLE]->(r:Role)
RETURN c.name AS company, collect({id: r.id, title: r.title}) AS roles
"""

CREATE_ROLE = """
MATCH (c:Company {name_key: $company_key})
CREATE (c)-[:HAS_ROLE]->(r:Role {
    id: $id, title: $title, seniority: $seniority, description: $description,
    language: $language, family: $family,
    created_by: $created_by, created_via: $created_via, created_at: datetime()
})
"""


async def _company_roles(tx: AsyncManagedTransaction, company: str) -> tuple[str, list[dict]]:
    record = await (
        await tx.run(LIST_COMPANY_ROLES, company_key=keys.normalize(company))
    ).single()
    if record is None:
        raise NotFound(f"Company '{company}'")
    return record["company"], record["roles"]


async def _ensure_role(
    tx: AsyncManagedTransaction, company: str, body: RoleIn, user_id: str, family: str | None
) -> ResolvedRef:
    company_name, roles = await _company_roles(tx, company)
    # Same role = same title, never the same id: a renamed role keeps its old id.
    if same := _find_same(roles, "title", body.title):
        return ResolvedRef(kind="role", id=same["id"], name=same["title"], created=False)
    new_id = await _free_id(tx, "Role", keys.role_id(company_name, body.title))
    await tx.run(
        CREATE_ROLE,
        company_key=keys.normalize(company_name),
        id=new_id,
        title=body.title,
        seniority=body.seniority,
        description=body.description,
        language=body.language,
        family=family,
        **_audit(user_id),
    )
    return ResolvedRef(kind="role", id=new_id, name=body.title, created=True)


async def _existing_role(tx: AsyncManagedTransaction, company: str, role_id: str) -> ResolvedRef:
    _, roles = await _company_roles(tx, company)
    role = next((r for r in roles if r["id"] == role_id), None)
    if role is None:
        raise Invalid(f"Role '{role_id}' does not belong to {company}")
    return ResolvedRef(kind="role", id=role["id"], name=role["title"], created=False)


# ---------- Project ----------

LIST_ROLE_PROJECTS = """
MATCH (r:Role {id: $role_id})
OPTIONAL MATCH (r)-[:HAS_PROJECT]->(p:Project)
RETURN collect({id: p.id, name: p.name}) AS projects
"""

CREATE_PROJECT = """
MATCH (r:Role {id: $role_id})
CREATE (r)-[:HAS_PROJECT]->(p:Project {
    id: $id, name: $name, focus: $focus, tech_stack: $tech_stack, language: $language,
    created_by: $created_by, created_via: $created_via, created_at: datetime()
})
"""


async def _role_projects(tx: AsyncManagedTransaction, role_id: str) -> list[dict]:
    record = await (await tx.run(LIST_ROLE_PROJECTS, role_id=role_id)).single()
    if record is None:
        raise NotFound(f"Role '{role_id}'")
    return record["projects"]


async def _ensure_project(
    tx: AsyncManagedTransaction, role_id: str, body: ProjectIn, user_id: str
) -> ResolvedRef:
    projects = await _role_projects(tx, role_id)
    new_id = keys.project_id(role_id, body.name)
    same = next((p for p in projects if p["id"] == new_id), None) or _find_same(
        projects, "name", body.name
    )
    if same:
        return ResolvedRef(kind="project", id=same["id"], name=same["name"], created=False)
    await tx.run(
        CREATE_PROJECT,
        role_id=role_id,
        id=new_id,
        name=body.name,
        focus=body.focus,
        tech_stack=body.tech_stack,
        language=body.language,
        **_audit(user_id),
    )
    return ResolvedRef(kind="project", id=new_id, name=body.name, created=True)


async def _existing_project(
    tx: AsyncManagedTransaction, role_id: str, project_id: str
) -> ResolvedRef:
    project = next((p for p in await _role_projects(tx, role_id) if p["id"] == project_id), None)
    if project is None:
        raise Invalid(f"Project '{project_id}' does not belong to this role")
    return ResolvedRef(kind="project", id=project["id"], name=project["name"], created=False)


# ---------- Interviewer ----------

LIST_COMPANY_INTERVIEWERS = """
MATCH (c:Company {name_key: $company_key})
OPTIONAL MATCH (c)<-[:WORKS_AT]-(iv:Interviewer)
RETURN c.name AS company, collect({id: iv.id, name: iv.name}) AS interviewers
"""

PERSONA_EXISTS = "MATCH (p:InterviewerPersona {id: $id}) RETURN p.id AS id"

CREATE_INTERVIEWER = """
MATCH (c:Company {name_key: $company_key})
CREATE (iv:Interviewer {
    id: $id, name: $name, title: $title, notes: $notes, linkedin_url: $linkedin_url,
    language: $language, voice: $voice,
    created_by: $created_by, created_via: $created_via, created_at: datetime()
})-[:WORKS_AT]->(c)
WITH iv
OPTIONAL MATCH (p:InterviewerPersona {id: $persona_id})
FOREACH (_ IN CASE WHEN p IS NULL THEN [] ELSE [1] END | CREATE (iv)-[:HAS_STYLE]->(p))
"""


async def _company_interviewers(
    tx: AsyncManagedTransaction, company: str
) -> tuple[str, list[dict]]:
    record = await (
        await tx.run(LIST_COMPANY_INTERVIEWERS, company_key=keys.normalize(company))
    ).single()
    if record is None:
        raise NotFound(f"Company '{company}'")
    return record["company"], record["interviewers"]


async def _ensure_interviewer(
    tx: AsyncManagedTransaction, company: str, body: InterviewerIn, user_id: str
) -> ResolvedRef:
    company_name, people = await _company_interviewers(tx, company)
    # Same person = same name, never the same id: a renamed interviewer keeps its old id.
    if same := _find_same(people, "name", body.name):
        return ResolvedRef(kind="interviewer", id=same["id"], name=same["name"], created=False)
    new_id = await _free_id(tx, "Interviewer", keys.interviewer_id(company_name, body.name))
    if body.persona_id and not await (await tx.run(PERSONA_EXISTS, id=body.persona_id)).single():
        raise Invalid(f"Interview style '{body.persona_id}' does not exist")
    await tx.run(
        CREATE_INTERVIEWER,
        company_key=keys.normalize(company_name),
        id=new_id,
        name=body.name,
        title=body.title,
        notes=body.notes,
        linkedin_url=str(body.linkedin_url) if body.linkedin_url else None,
        language=body.language,
        persona_id=body.persona_id,
        voice=body.voice,
        **_audit(user_id),
    )
    return ResolvedRef(kind="interviewer", id=new_id, name=body.name, created=True)


# ---------- Questions ----------

# Provenance rank: lower is stronger. A report from a stronger source upgrades
# the question (e.g. a web question confirmed in a real interview).
SOURCE_RANK = {"real_interview": 0, "contributed": 1, "web": 2}


@dataclass
class PreparedQuestion:
    """A question ready to write: resolved interviewers, fingerprint, provenance."""

    draft: QuestionDraft
    interviewer_ids: list[str]
    vector: list[float] | None  # required unless it is merged into an existing one
    source: str  # real_interview | contributed | web
    source_urls: list[str] = field(default_factory=list)
    # generic | industry | company; None = unknown, never borrowed (m004 backfills)
    borrow_scope: str | None = None


# Parent is a Role, a Project, or a Company (by name key: a question asked in
# all its roles); one labelled lookup each so the indexes are used.
_PARENT = """
CALL () {
    MATCH (r:Role {id: $parent_id}) RETURN r AS parent
    UNION
    MATCH (p:Project {id: $parent_id}) RETURN p AS parent
    UNION
    MATCH (c:Company {name_key: $parent_id}) RETURN c AS parent
}
"""

PARENT_QUESTIONS = _PARENT + """
OPTIONAL MATCH (parent)-[:ASKS]->(q:Question)
RETURN collect({id: q.id, text: q.text, code: q.code_snippet}) AS questions
"""

# A merge target must belong to the role (directly or via one of its projects) or
# be one of its company's questions for all roles; for a company question
# (role_id null) it may be any question of the company.
QUESTION_IN_SCOPE = """
MATCH (c:Company {name_key: $company_key})
OPTIONAL MATCH (c)-[:ASKS]->(q0:Question {id: $question_id})
OPTIONAL MATCH (c)-[:HAS_ROLE]->(r:Role)-[:ASKS]->(q1:Question {id: $question_id})
WHERE $role_id IS NULL OR r.id = $role_id
OPTIONAL MATCH (c)-[:HAS_ROLE]->(r2:Role)-[:HAS_PROJECT]->(:Project)-[:ASKS]->(q2:Question {id: $question_id})
WHERE $role_id IS NULL OR r2.id = $role_id
WITH coalesce(q0, q1, q2) AS q WHERE q IS NOT NULL AND q.merged_into IS NULL
RETURN q.id AS id, q.text AS text
"""

CREATE_QUESTION = _PARENT + """
CREATE (parent)-[:ASKS]->(q:Question {
    id: $id, text: $text, type: $type, difficulty: $difficulty, source: $source,
    verified: $source <> 'web', embedding_model: $embedding_model, borrow_scope: $borrow_scope,
    image_id: $image_id, image_description: $image_description, follow_ups: $follow_ups,
    code_snippet: $code_snippet, code_language: $code_language, language: $language,
    created_by: $created_by, created_via: $created_via, created_at: datetime()
})
WITH q
CALL db.create.setNodeVectorProperty(q, 'embedding', $vector)
"""

# Every submission is a report: new questions get their first one, duplicates
# another one. The original wording is kept, so a wrong merge can be undone.
ADD_REPORT = """
MATCH (q:Question {id: $question_id})
CREATE (q)-[:HAS_REPORT]->(rep:Report {
    id: randomUUID(), source: $source, original_text: $text, date: $date, note: $note,
    answer_tip: $answer_tip, source_urls: $source_urls, created_by: $created_by, created_at: datetime()
})
// A question saved before languages were tracked learns it from a new report.
SET q.language = coalesce(q.language, $language)
WITH q, rep,
     CASE coalesce(q.source, 'contributed')
         WHEN 'real_interview' THEN 0 WHEN 'contributed' THEN 1 ELSE 2
     END AS current_rank
FOREACH (_ IN CASE WHEN $rank < current_rank THEN [1] ELSE [] END |
    SET q.source = $source, q.verified = $source <> 'web'
)
// A duplicate reported with an image gives the question its image if it had none.
FOREACH (_ IN CASE WHEN $image_id IS NOT NULL AND q.image_id IS NULL THEN [1] ELSE [] END |
    SET q.image_id = $image_id, q.image_description = $image_description
)
// The same for code: a duplicate that brings code gives it to a question without.
FOREACH (_ IN CASE WHEN $code_snippet IS NOT NULL AND q.code_snippet IS NULL THEN [1] ELSE [] END |
    SET q.code_snippet = $code_snippet, q.code_language = $code_language
)
// Follow-ups not known yet are added after the existing ones (same text, any case = known).
WITH q, rep, coalesce(q.follow_ups, []) AS known
SET q.follow_ups = (known + [f IN $follow_ups
    WHERE NOT toLower(trim(f)) IN [k IN known | toLower(trim(k))]])[0..$max_follow_ups]
WITH q, rep
// Everyone who asked it (a panel can be several people); one report either way.
OPTIONAL MATCH (iv:Interviewer) WHERE iv.id IN $interviewer_ids
WITH q, rep, collect(iv) AS panel
FOREACH (iv IN panel |
    CREATE (rep)-[:WITH_INTERVIEWER]->(iv)
    CREATE (q)-[:ASKED_BY {source: 'user_report', date: $date, note: $note}]->(iv)
)
WITH q
MATCH (q)-[:HAS_REPORT]->(reports:Report)
RETURN count(reports) AS times_reported
"""


async def _report(
    tx: AsyncManagedTransaction, question_id: str, item: PreparedQuestion, user_id: str
) -> int:
    record = await (
        await tx.run(
            ADD_REPORT,
            question_id=question_id,
            source=item.source,
            rank=SOURCE_RANK[item.source],
            text=item.draft.text,
            date=item.draft.date,
            note=item.draft.note,
            answer_tip=item.draft.answer_tip,
            language=item.draft.language,
            source_urls=item.source_urls,
            image_id=item.draft.image_id,
            image_description=item.draft.image_description,
            code_snippet=item.draft.code_snippet,
            code_language=item.draft.code_language,
            follow_ups=item.draft.follow_ups,
            max_follow_ups=MAX_FOLLOW_UPS,
            interviewer_ids=item.interviewer_ids,
            created_by=user_id,
        )
    ).single()
    return record["times_reported"]


async def _company_key_of_role(tx: AsyncManagedTransaction, role_id: str | None) -> str:
    row = await (
        await tx.run("MATCH (c:Company)-[:HAS_ROLE]->(:Role {id: $id}) RETURN c.name_key AS key", id=role_id)
    ).single()
    return row["key"] if row else ""


async def add_questions(
    tx: AsyncManagedTransaction,
    *,
    parent_id: str,
    role_id: str | None,
    items: list[PreparedQuestion],
    user_id: str,
    created_via: str = "contribution",
    company_key: str | None = None,
) -> tuple[list[EntityRef], list[MergedRef]]:
    """Write questions under a role/project. Returns (created, merged into existing).

    An item is merged when the caller says so (draft.merge_into, after the user or
    the judge decided) or when its text is identical to an existing one.
    """
    record = await (await tx.run(PARENT_QUESTIONS, parent_id=parent_id)).single()
    existing = [q for q in record["questions"] if q["id"]] if record else []
    # Same text and same code (or both none) = the same question.
    seen = {(keys.normalize(q["text"]), q.get("code") or ""): q for q in existing}

    created: list[EntityRef] = []
    merged: list[MergedRef] = []
    for item in items:
        target = None
        if item.draft.merge_into:
            row = await (
                await tx.run(
                    QUESTION_IN_SCOPE,
                    company_key=company_key or await _company_key_of_role(tx, role_id),
                    role_id=role_id,
                    question_id=item.draft.merge_into,
                )
            ).single()
            if row is None:
                raise Invalid(f"Question '{item.draft.merge_into}' does not belong to this role or company")
            target = {"id": row["id"], "text": row["text"]}
        else:
            target = seen.get((keys.normalize(item.draft.text), item.draft.code_snippet or ""))

        if target:
            times = await _report(tx, target["id"], item, user_id)
            merged.append(
                MergedRef(
                    kind="question",
                    id=target["id"],
                    name=target["text"],
                    submitted_text=item.draft.text,
                    times_reported=times,
                )
            )
            continue

        if item.vector is None:
            raise ValueError("A new question needs its embedding")
        new_id = f"{parent_id}-q-{uuid4().hex[:8]}"
        await tx.run(
            CREATE_QUESTION,
            parent_id=parent_id,
            id=new_id,
            text=item.draft.text,
            type=item.draft.type,
            difficulty=item.draft.difficulty,
            source=item.source,
            vector=item.vector,
            embedding_model=embedding_model(),
            borrow_scope=item.borrow_scope,
            image_id=item.draft.image_id,
            image_description=item.draft.image_description,
            code_snippet=item.draft.code_snippet,
            code_language=item.draft.code_language,
            language=item.draft.language,
            follow_ups=item.draft.follow_ups,
            created_by=user_id,
            created_via=created_via,
        )
        await _report(tx, new_id, item, user_id)
        seen[(keys.normalize(item.draft.text), item.draft.code_snippet or "")] = {"id": new_id, "text": item.draft.text}
        created.append(EntityRef(kind="question", id=new_id, name=item.draft.text))
    return created, merged


# ---------- Good to know (Tip nodes) ----------
# Shared knowledge about a company or a role that is not a question. Each
# submission of an entry is a TipReport; an entry that means the same as an
# existing one is counted again instead of repeated (the router decides that
# with embeddings and the judge, before the transaction).


@dataclass
class PreparedTip:
    text: str
    kind: str
    language: str | None
    vector: list[float] | None  # required unless merged
    merge_into: str | None = None  # existing Tip id of the same company/role


# Scope is a Company (by name key) or a Role (by id); one labelled lookup each.
_TIP_SCOPE = """
CALL () {
    MATCH (c:Company {name_key: $scope_key}) WHERE $scope_label = 'Company' RETURN c AS scope
    UNION
    MATCH (r:Role {id: $scope_key}) WHERE $scope_label = 'Role' RETURN r AS scope
}
"""

SCOPE_TIPS = _TIP_SCOPE + """
OPTIONAL MATCH (scope)<-[:FOR]-(t:Tip)
RETURN collect({id: t.id, text: t.text}) AS tips
"""

CREATE_TIP = _TIP_SCOPE + """
CREATE (t:Tip {
    id: $id, text: $text, kind: $kind, language: $language, times_reported: 1,
    embedding_model: $embedding_model,
    created_by: $created_by, created_via: 'contribution', created_at: datetime()
})-[:FOR]->(scope)
CREATE (t)-[:HAS_REPORT]->(:TipReport {
    id: randomUUID(), original_text: $text, created_by: $created_by, created_at: datetime()
})
WITH t
CALL db.create.setNodeVectorProperty(t, 'embedding', $vector)
"""

REPORT_TIP = _TIP_SCOPE + """
MATCH (scope)<-[:FOR]-(t:Tip {id: $tip_id})
SET t.times_reported = coalesce(t.times_reported, 1) + 1, t.last_reported_at = datetime()
CREATE (t)-[:HAS_REPORT]->(:TipReport {
    id: randomUUID(), original_text: $text, created_by: $created_by, created_at: datetime()
})
RETURN t.id AS id
"""


async def _add_tips(
    tx: AsyncManagedTransaction,
    *,
    scope_label: str,
    scope_key: str,
    tips: list[PreparedTip],
    user_id: str,
) -> tuple[int, int]:
    """Store entries for a Company (scope_key = name key) or Role (id). Returns (added, merged)."""
    if not tips:
        return 0, 0
    params = {"scope_label": scope_label, "scope_key": scope_key}
    record = await (await tx.run(SCOPE_TIPS, **params)).single()
    seen = {keys.normalize(t["text"]): t["id"] for t in (record["tips"] if record else []) if t["id"]}
    added = merged = 0
    for tip in tips:
        target = tip.merge_into or seen.get(keys.normalize(tip.text))
        if target:
            row = await (
                await tx.run(REPORT_TIP, **params, tip_id=target, text=tip.text, created_by=user_id)
            ).single()
            if row is None:
                raise Invalid(f"Good to know entry '{target}' does not belong here")
            merged += 1
            continue
        if tip.vector is None:
            raise ValueError("A new Good to know entry needs its embedding")
        new_id = str(uuid4())
        await tx.run(
            CREATE_TIP,
            **params,
            id=new_id,
            text=tip.text,
            kind=tip.kind,
            language=tip.language,
            vector=tip.vector,
            embedding_model=embedding_model(),
            created_by=user_id,
        )
        seen[keys.normalize(tip.text)] = new_id
        added += 1
    return added, merged


SET_LANGUAGE_IF_NONE = """
MATCH (r:Role {id: $role_id}) WHERE r.language IS NULL
SET r.language = $language
"""


# ---------- Bundle: company + role + project + questions, all or nothing ----------


@dataclass
class PreparedGroup:
    """What the router computed for one role group before the transaction."""

    vectors: list[list[float] | None]  # per question; None if merged
    scopes: list[str | None]  # borrow scope per question
    role_family: str | None  # for a new role (None = backfilled later by m003)
    tips: list[PreparedTip]


async def _prepare_items(
    tx: AsyncManagedTransaction,
    questions: list[QuestionDraft],
    vectors: list[list[float] | None],
    scopes: list[str | None],
    company: ResolvedRef,
    people: list[dict],
    user_id: str,
) -> list[PreparedQuestion]:
    """Questions with their interviewers resolved (known at the company, or new)."""
    items: list[PreparedQuestion] = []
    for q, vector, scope in zip(questions, vectors, scopes, strict=True):
        interviewer_ids: list[str] = []
        for choice in q.interviewers:
            if choice.existing_id:
                if not any(p["id"] == choice.existing_id for p in people):
                    raise Invalid(f"Interviewer '{choice.existing_id}' does not work at {company.name}")
                person_id = choice.existing_id
            else:
                # Matched against people already known at the company, so a
                # name typed again is not created twice.
                ref = await _ensure_interviewer(tx, company.id, InterviewerIn(name=choice.new_name), user_id)
                person_id = ref.id
            if person_id not in interviewer_ids:
                interviewer_ids.append(person_id)
        items.append(
            PreparedQuestion(
                draft=q,
                interviewer_ids=interviewer_ids,
                vector=vector,
                source="real_interview" if q.asked_in_real_interview else "contributed",
                borrow_scope=scope,
            )
        )
    return items


async def save_bundle(
    session: AsyncSession,
    body: BundleIn,
    user_id: str,
    groups: list[PreparedGroup],
    company_tips: list[PreparedTip],
    company_questions: PreparedGroup | None = None,
) -> BundleResult:
    """groups[i] belongs to body.roles[i]; company_questions to body.company_questions
    (its role_family and tips are unused). Everything in one transaction."""
    async def _save(tx: AsyncManagedTransaction) -> BundleResult:
        if body.company.new:
            company = await _ensure_company(tx, body.company.new, user_id)
        else:
            name = await _find_company(tx, body.company.existing or "")
            if name is None:
                raise NotFound(f"Company '{body.company.existing}'")
            company = ResolvedRef(kind="company", id=name, name=name, created=False)

        _, people = await _company_interviewers(tx, company.id)
        results: list[RoleGroupResult] = []
        tips_added = tips_merged = 0
        for group, prepared in zip(body.roles, groups, strict=True):
            if group.role.new:
                role = await _ensure_role(tx, company.id, group.role.new, user_id, prepared.role_family)
            else:
                role = await _existing_role(tx, company.id, group.role.existing_id or "")
            if body.interview_language:
                await tx.run(SET_LANGUAGE_IF_NONE, role_id=role.id, language=body.interview_language)

            project = None
            if group.project and group.project.new:
                project = await _ensure_project(tx, role.id, group.project.new, user_id)
            elif group.project and group.project.existing_id:
                project = await _existing_project(tx, role.id, group.project.existing_id)

            items = await _prepare_items(
                tx, group.questions, prepared.vectors, prepared.scopes, company, people, user_id
            )
            created, merged = await add_questions(
                tx,
                parent_id=project.id if project else role.id,
                role_id=role.id,
                items=items,
                user_id=user_id,
            )
            added, merged_tips = await _add_tips(
                tx, scope_label="Role", scope_key=role.id, tips=prepared.tips, user_id=user_id
            )
            tips_added, tips_merged = tips_added + added, tips_merged + merged_tips
            results.append(
                RoleGroupResult(role=role, project=project, questions_created=created, questions_merged=merged)
            )

        company_created: list[EntityRef] = []
        company_merged: list[MergedRef] = []
        if body.company_questions and company_questions:
            items = await _prepare_items(
                tx, body.company_questions, company_questions.vectors, company_questions.scopes,
                company, people, user_id,
            )
            company_created, company_merged = await add_questions(
                tx,
                parent_id=keys.normalize(company.id),
                role_id=None,
                company_key=keys.normalize(company.id),
                items=items,
                user_id=user_id,
            )

        added, merged_tips = await _add_tips(
            tx, scope_label="Company", scope_key=keys.normalize(company.id), tips=company_tips, user_id=user_id
        )
        return BundleResult(
            company=company,
            roles=results,
            company_questions_created=company_created,
            company_questions_merged=company_merged,
            tips_added=tips_added + added,
            tips_merged=tips_merged + merged_tips,
        )

    return await _write_retrying(session, _save)


# ---------- Single-item operations (used by the import script and the API) ----------


async def _create_single(session: AsyncSession, fn) -> EntityRef:
    """Run an _ensure_* helper; an existing match is reported as AlreadyExists."""
    ref: ResolvedRef = await _write_retrying(session, fn)
    if not ref.created:
        raise AlreadyExists(EntityRef(kind=ref.kind, id=ref.id, name=ref.name))
    return EntityRef(kind=ref.kind, id=ref.id, name=ref.name)


async def create_company(session: AsyncSession, body: CompanyIn, user_id: str) -> EntityRef:
    return await _create_single(session, lambda tx: _ensure_company(tx, body, user_id))


async def create_role(
    session: AsyncSession, company_name: str, body: RoleIn, user_id: str, family: str | None
) -> EntityRef:
    return await _create_single(
        session, lambda tx: _ensure_role(tx, company_name, body, user_id, family)
    )


async def create_project(
    session: AsyncSession, role_id: str, body: ProjectIn, user_id: str
) -> EntityRef:
    return await _create_single(session, lambda tx: _ensure_project(tx, role_id, body, user_id))


async def create_interviewer(
    session: AsyncSession, company_name: str, body: InterviewerIn, user_id: str
) -> EntityRef:
    return await _create_single(
        session, lambda tx: _ensure_interviewer(tx, company_name, body, user_id)
    )


QUESTION_CONTEXT = """
MATCH (c:Company)-[:HAS_ROLE]->(r:Role {id: $role_id})
RETURN c.name AS company
"""


async def create_question(
    session: AsyncSession,
    body: QuestionIn,
    user_id: str,
    vector: list[float],
    borrow_scope: str | None = None,
) -> EntityRef:
    async def _create(tx: AsyncManagedTransaction) -> EntityRef:
        record = await (await tx.run(QUESTION_CONTEXT, role_id=body.role_id)).single()
        if record is None:
            raise NotFound(f"Role '{body.role_id}'")
        parent_id = body.role_id
        if body.project_id:
            parent_id = (await _existing_project(tx, body.role_id, body.project_id)).id
        interviewer_id = None
        if body.asked_by:
            _, people = await _company_interviewers(tx, record["company"])
            if not any(p["id"] == body.asked_by.interviewer_id for p in people):
                raise Invalid(
                    f"Interviewer '{body.asked_by.interviewer_id}' does not work at this company"
                )
            interviewer_id = body.asked_by.interviewer_id
        draft = QuestionDraft(
            text=body.text,
            type=body.type,
            difficulty=body.difficulty,
            asked_in_real_interview=body.asked_in_real_interview,
            date=body.asked_by.date if body.asked_by else None,
            note=body.asked_by.note if body.asked_by else None,
        )
        source = "real_interview" if body.asked_in_real_interview else "contributed"
        created, merged = await add_questions(
            tx,
            parent_id=parent_id,
            role_id=body.role_id,
            items=[
                PreparedQuestion(
                    draft,
                    [interviewer_id] if interviewer_id else [],
                    vector,
                    source,
                    borrow_scope=borrow_scope,
                )
            ],
            user_id=user_id,
        )
        if merged:  # identical text: the existing question got another report
            raise AlreadyExists(EntityRef(kind="question", id=merged[0].id, name=merged[0].name))
        return created[0]

    return await session.execute_write(_create)


# ---------- Lookups ----------


async def role_families(session: AsyncSession) -> list[str]:
    result = await session.run(
        "MATCH (r:Role) WHERE r.family IS NOT NULL RETURN DISTINCT r.family AS f ORDER BY f"
    )
    return [r["f"] for r in await result.data()]


async def find_company(session: AsyncSession, name: str) -> str | None:
    """Canonical name of a company, matched case- and whitespace-insensitively."""
    return await session.execute_read(lambda tx: _find_company(tx, name))


# ---------- Pickers ----------


async def list_industries(session: AsyncSession) -> list[str]:
    result = await session.run("MATCH (i:Industry) RETURN i.name AS name ORDER BY name")
    return [r["name"] for r in await result.data()]


async def list_personas(session: AsyncSession) -> list[dict]:
    result = await session.run(
        """MATCH (p:InterviewerPersona)
           RETURN p.id AS id, p.name AS name, p.style AS style, p.tone AS tone
           ORDER BY name"""
    )
    return await result.data()
