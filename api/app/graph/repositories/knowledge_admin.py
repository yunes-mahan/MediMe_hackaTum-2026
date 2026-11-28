"""Admin view of the question bank: overview, filtered lists and graph data.

Questions belong to a role directly or through one of its projects
(`Role -[ASKS]-> Question`, `Role -[HAS_PROJECT]-> Project -[ASKS]-> Question`).
"""
from __future__ import annotations

from neo4j import AsyncSession

from app.graph import keys

PAGE_SIZE = 50
GRAPH_MAX_NODES = 300

# Every question with the role and company it belongs to (role null = all roles
# of the company). Questions merged into another as a follow-up are not listed.
_QUESTIONS_WITH_PLACE = """
CALL () {
    MATCH (c:Company)-[:HAS_ROLE]->(r:Role)-[:ASKS]->(q:Question) RETURN q, r, c
    UNION
    MATCH (c:Company)-[:HAS_ROLE]->(r:Role)-[:HAS_PROJECT]->(:Project)-[:ASKS]->(q:Question) RETURN q, r, c
    UNION
    MATCH (c:Company)-[:ASKS]->(q:Question) RETURN q, null AS r, c
}
WITH q, r, c WHERE q.merged_into IS NULL
OPTIONAL MATCH (i:Industry)-[:HAS_COMPANY]->(c)
"""


_SCOPED_OVERVIEW = """
CALL () { MATCH (c:Company) WHERE c.name IN $allowed RETURN count(c) AS companies }
CALL () { MATCH (i:Industry)-[:HAS_COMPANY]->(c:Company) WHERE c.name IN $allowed RETURN count(DISTINCT i) AS industries }
CALL () { MATCH (c:Company)-[:HAS_ROLE]->(r:Role) WHERE c.name IN $allowed RETURN count(r) AS roles }
CALL () { MATCH (iv:Interviewer)-[:WORKS_AT]->(c:Company) WHERE c.name IN $allowed RETURN count(DISTINCT iv) AS interviewers }
CALL () {
""" + "\n".join("    " + line for line in _QUESTIONS_WITH_PLACE.strip().splitlines()) + """
    WITH q, c WHERE c.name IN $allowed
    RETURN count(DISTINCT q) AS questions,
           collect(coalesce(q.source, 'contributed')) AS sources,
           collect(coalesce(q.type, 'unknown')) AS types
}
RETURN industries, companies, roles, interviewers, questions, sources, types
"""


async def overview(session: AsyncSession, allowed: list[str] | None = None) -> dict:
    """Totals of everything, or (allowed) only of these companies."""
    if allowed is not None:
        data = (await (await session.run(_SCOPED_OVERVIEW, allowed=allowed)).single()).data()
        count = lambda values: {v: values.count(v) for v in sorted(set(values))}  # noqa: E731
        data["questions_by_source"] = count(data.pop("sources"))
        data["questions_by_type"] = count(data.pop("types"))
        return data
    record = await (
        await session.run(
            """
            CALL () { MATCH (n:Industry) RETURN count(n) AS industries }
            CALL () { MATCH (n:Company) RETURN count(n) AS companies }
            CALL () { MATCH (n:Role) RETURN count(n) AS roles }
            CALL () { MATCH (n:Interviewer) RETURN count(n) AS interviewers }
            CALL () {
                MATCH (q:Question)
                RETURN count(q) AS questions,
                       collect(coalesce(q.source, 'contributed')) AS sources,
                       collect(coalesce(q.type, 'unknown')) AS types
            }
            RETURN industries, companies, roles, interviewers, questions, sources, types"""
        )
    ).single()
    data = record.data()
    count = lambda values: {v: values.count(v) for v in sorted(set(values))}  # noqa: E731
    data["questions_by_source"] = count(data.pop("sources"))
    data["questions_by_type"] = count(data.pop("types"))
    return data


_QUESTION_FILTER = """
WITH DISTINCT q, r, c, i
WHERE ($allowed IS NULL OR c.name IN $allowed)
  AND ($industry IS NULL OR i.name = $industry)
  AND ($company IS NULL OR c.name = $company)
  AND ($role_id IS NULL OR r.id = $role_id)
  AND ($type IS NULL OR q.type = $type)
  AND ($source IS NULL OR coalesce(q.source, 'contributed') = $source)
  AND ($has_image IS NULL OR (q.image_id IS NOT NULL) = $has_image)
  AND ($has_code IS NULL OR (q.code_snippet IS NOT NULL) = $has_code)
  AND ($search IS NULL
       OR toLower(q.text) CONTAINS $search
       OR any(f IN coalesce(q.follow_ups, []) WHERE toLower(f) CONTAINS $search))
"""


async def list_questions(
    session: AsyncSession,
    *,
    industry: str | None = None,
    company: str | None = None,
    role_id: str | None = None,
    type: str | None = None,
    source: str | None = None,
    has_image: bool | None = None,
    has_code: bool | None = None,
    search: str | None = None,
    page: int = 1,
    allowed: list[str] | None = None,
) -> tuple[list[dict], int]:
    """(questions on this page, total matching all filters). allowed: company names
    the person may see (None = all)."""
    params = dict(
        allowed=allowed,
        industry=industry, company=company, role_id=role_id, type=type, source=source,
        has_image=has_image, has_code=has_code,
        search=search.strip().lower() if search and search.strip() else None,
    )
    total = (
        await (await session.run(_QUESTIONS_WITH_PLACE + _QUESTION_FILTER + "RETURN count(q) AS n", **params)).single()
    )["n"]
    result = await session.run(
        _QUESTIONS_WITH_PLACE
        + _QUESTION_FILTER
        + """
        WITH q, r, c ORDER BY c.name, r.title, q.text SKIP $skip LIMIT $limit
        OPTIONAL MATCH (q)-[:HAS_REPORT]->(rep:Report)
        RETURN q.id AS id, q.text AS text, q.type AS type, q.difficulty AS difficulty,
               coalesce(q.source, 'contributed') AS source, q.borrow_scope AS borrow_scope,
               q.language AS language, coalesce(q.follow_ups, []) AS follow_ups,
               q.image_id IS NOT NULL AS has_image, q.code_snippet IS NOT NULL AS has_code,
               c.name AS company, r.id AS role_id, r.title AS role_title,
               count(rep) AS reports, q.updated_at AS updated_at
        ORDER BY company, role_title, text""",
        **params, skip=(page - 1) * PAGE_SIZE, limit=PAGE_SIZE,
    )
    rows = await result.data()
    for row in rows:
        if row["updated_at"] is not None:
            row["updated_at"] = row["updated_at"].to_native()
    return rows, total


async def list_companies(session: AsyncSession, allowed: list[str] | None = None) -> list[dict]:
    result = await session.run(
        """
        MATCH (c:Company) WHERE $allowed IS NULL OR c.name IN $allowed
        OPTIONAL MATCH (i:Industry)-[:HAS_COMPANY]->(c)
        OPTIONAL MATCH (c)-[:HAS_ROLE]->(r:Role)
        OPTIONAL CALL (r, c) {
            MATCH (r)-[:ASKS]->(q:Question) RETURN q
            UNION
            MATCH (r)-[:HAS_PROJECT]->(:Project)-[:ASKS]->(q:Question) RETURN q
            UNION
            MATCH (c)-[:ASKS]->(q:Question) RETURN q
        }
        WITH c, i, r, q WHERE q IS NULL OR q.merged_into IS NULL
        RETURN c.name AS name, i.name AS industry, c.website AS website, c.hq AS hq,
               count(DISTINCT r) AS roles, count(DISTINCT q) AS questions
        ORDER BY name""",
        allowed=allowed,
    )
    return await result.data()


async def list_roles(session: AsyncSession, allowed: list[str] | None = None) -> list[dict]:
    result = await session.run(
        """
        MATCH (c:Company)-[:HAS_ROLE]->(r:Role) WHERE $allowed IS NULL OR c.name IN $allowed
        OPTIONAL CALL (r) {
            MATCH (r)-[:ASKS]->(q:Question) RETURN q
            UNION
            MATCH (r)-[:HAS_PROJECT]->(:Project)-[:ASKS]->(q:Question) RETURN q
        }
        WITH c, r, q WHERE q IS NULL OR q.merged_into IS NULL
        OPTIONAL MATCH (q)-[:ASKED_BY]->(iv:Interviewer)
        RETURN r.id AS id, r.title AS title, r.seniority AS seniority, r.description AS description,
               c.name AS company, count(DISTINCT q) AS questions, count(DISTINCT iv) AS interviewers
        ORDER BY company, title""",
        allowed=allowed,
    )
    return await result.data()


async def list_interviewers(session: AsyncSession, allowed: list[str] | None = None) -> list[dict]:
    result = await session.run(
        """
        MATCH (iv:Interviewer)
        OPTIONAL MATCH (iv)-[:WORKS_AT]->(c:Company)
        WITH iv, c WHERE $allowed IS NULL OR c.name IN $allowed
        OPTIONAL MATCH (q:Question)-[:ASKED_BY]->(iv)
        RETURN iv.id AS id, iv.name AS name, iv.title AS title, c.name AS company,
               count(DISTINCT q) AS questions
        ORDER BY company, name""",
        allowed=allowed,
    )
    return await result.data()


async def graph(
    session: AsyncSession, *, company: str | None = None, industry: str | None = None,
    max_nodes: int = GRAPH_MAX_NODES, allowed: list[str] | None = None,
) -> dict:
    """Nodes and edges for one company or industry; structure first, then questions."""
    rows = await (
        await session.run(
            """
            MATCH (c:Company)
            OPTIONAL MATCH (i:Industry)-[:HAS_COMPANY]->(c)
            WITH c, i WHERE (($company IS NOT NULL AND c.name = $company)
                          OR ($industry IS NOT NULL AND i.name = $industry))
                         AND ($allowed IS NULL OR c.name IN $allowed)
            OPTIONAL MATCH (c)-[:HAS_ROLE]->(r:Role)
            OPTIONAL CALL (r) {
                MATCH (r)-[:ASKS]->(q:Question) RETURN q
                UNION
                MATCH (r)-[:HAS_PROJECT]->(:Project)-[:ASKS]->(q:Question) RETURN q
            }
            OPTIONAL MATCH (q)-[:ASKED_BY]->(iv:Interviewer)
            RETURN i.name AS industry, c.name AS company, r.id AS role_id, r.title AS role_title,
                   q.id AS question_id, q.text AS question_text, q.type AS question_type,
                   iv.id AS interviewer_id, iv.name AS interviewer_name""",
            company=company, industry=industry, allowed=allowed,
        )
    ).data()

    # Collect by kind; order of kinds decides what survives the cap.
    kinds: dict[str, dict[str, dict]] = {k: {} for k in ("industry", "company", "role", "interviewer", "question")}
    edges: set[tuple[str, str, str]] = set()
    for row in rows:
        ind = f"industry:{row['industry']}" if row["industry"] else None
        com = f"company:{row['company']}"
        kinds["company"][com] = {"id": com, "kind": "company", "label": row["company"], "ref": row["company"]}
        if ind:
            kinds["industry"][ind] = {"id": ind, "kind": "industry", "label": row["industry"], "ref": row["industry"]}
            edges.add((ind, com, "HAS_COMPANY"))
        if row["role_id"]:
            rol = f"role:{row['role_id']}"
            kinds["role"][rol] = {"id": rol, "kind": "role", "label": row["role_title"], "ref": row["role_id"]}
            edges.add((com, rol, "HAS_ROLE"))
            if row["question_id"]:
                que = f"question:{row['question_id']}"
                kinds["question"][que] = {
                    "id": que, "kind": "question", "label": row["question_text"],
                    "ref": row["question_id"], "type": row["question_type"],
                }
                edges.add((rol, que, "ASKS"))
                if row["interviewer_id"]:
                    ivn = f"interviewer:{row['interviewer_id']}"
                    kinds["interviewer"][ivn] = {
                        "id": ivn, "kind": "interviewer", "label": row["interviewer_name"], "ref": row["interviewer_id"],
                    }
                    edges.add((que, ivn, "ASKED_BY"))

    nodes: list[dict] = []
    for kind in ("industry", "company", "role", "interviewer", "question"):
        nodes.extend(kinds[kind].values())
    total = len(nodes)
    nodes = nodes[:max_nodes]
    kept = {n["id"] for n in nodes}
    return {
        "nodes": nodes,
        "edges": [{"source": s, "target": t, "type": ty} for s, t, ty in sorted(edges) if s in kept and t in kept],
        "truncated": total > max_nodes,
        "total_nodes": total,
    }


# ---------- Fixing entries ----------
# Edits change only the given fields and record who made them; ids never change.

class NotFound(Exception):
    pass


class Conflict(Exception):
    """Refused with a reason the admin can act on (name taken, still has questions)."""


async def get_question_for_edit(session: AsyncSession, question_id: str) -> dict | None:
    record = await (
        await session.run(
            """MATCH (q:Question {id: $id})
               RETURN q.text AS text, q.image_description AS image_description, q.code_snippet AS code_snippet""",
            id=question_id,
        )
    ).single()
    return record.data() if record else None


async def update_question(
    session: AsyncSession,
    question_id: str,
    changes: dict,
    admin_id: str,
    embedding: list[float] | None = None,
    embedding_model: str | None = None,
) -> None:
    result = await session.run(
        """MATCH (q:Question {id: $id})
           SET q += $changes, q.updated_by = $admin, q.updated_at = datetime()
           RETURN q.id AS id""",
        id=question_id, changes=changes, admin=admin_id,
    )
    if await result.single() is None:
        raise NotFound(f"Question '{question_id}'")
    if embedding is not None:
        # New fingerprint for duplicate detection and selection.
        await session.run(
            """MATCH (q:Question {id: $id})
               CALL db.create.setNodeVectorProperty(q, 'embedding', $embedding)
               SET q.embedding_model = $model""",
            id=question_id, embedding=embedding, model=embedding_model,
        )


async def update_company(session: AsyncSession, name: str, changes: dict, admin_id: str) -> str:
    """Returns the company's (possibly new) name. Pass "industry" to relink (None = no industry)."""
    if await (await session.run("MATCH (c:Company {name: $name}) RETURN c", name=name)).single() is None:
        raise NotFound(f"Company '{name}'")
    if "name" in changes and changes["name"] != name:
        new_key = keys.normalize(changes["name"])
        taken = await (
            await session.run(
                "MATCH (c:Company {name_key: $k}) WHERE c.name <> $name RETURN c.name AS name", k=new_key, name=name
            )
        ).single()
        if taken:
            raise Conflict(f"A company called '{taken['name']}' already exists")
        changes = {**changes, "name_key": new_key}
    relink = "industry" in changes
    industry = changes.get("industry")
    props = {k: v for k, v in changes.items() if k != "industry"}
    await session.run(
        """MATCH (c:Company {name: $name})
           SET c += $props, c.updated_by = $admin, c.updated_at = datetime()""",
        name=name, props=props, admin=admin_id,
    )
    new_name = props.get("name", name)
    if relink:
        await session.run("MATCH (:Industry)-[old:HAS_COMPANY]->(:Company {name: $name}) DELETE old", name=new_name)
        if industry:
            # Reuse an existing industry spelled differently ("aerospace" -> "Aerospace").
            existing = await (
                await session.run(
                    "MATCH (i:Industry) WHERE toLower(i.name) = toLower($n) RETURN i.name AS name LIMIT 1", n=industry
                )
            ).single()
            await session.run(
                """MERGE (i:Industry {name: $industry})
                   WITH i MATCH (c:Company {name: $name}) MERGE (i)-[:HAS_COMPANY]->(c)""",
                industry=existing["name"] if existing else industry, name=new_name,
            )
    return new_name


async def _update_simple(session: AsyncSession, label: str, node_id: str, changes: dict, admin_id: str) -> None:
    result = await session.run(
        f"""MATCH (n:{label} {{id: $id}})
            SET n += $changes, n.updated_by = $admin, n.updated_at = datetime()
            RETURN n.id AS id""",
        id=node_id, changes=changes, admin=admin_id,
    )
    if await result.single() is None:
        raise NotFound(f"{label} '{node_id}'")


async def update_role(session: AsyncSession, role_id: str, changes: dict, admin_id: str) -> None:
    await _update_simple(session, "Role", role_id, changes, admin_id)


async def update_interviewer(session: AsyncSession, interviewer_id: str, changes: dict, admin_id: str) -> None:
    await _update_simple(session, "Interviewer", interviewer_id, changes, admin_id)


async def delete_question(session: AsyncSession, question_id: str) -> str:
    """Deletes the question and its reports; returns its text for the log."""
    record = await (
        await session.run(
            """MATCH (q:Question {id: $id})
               OPTIONAL MATCH (q)-[:HAS_REPORT]->(rep:Report)
               WITH q, q.text AS text, collect(rep) AS reports
               FOREACH (r IN reports | DETACH DELETE r)
               DETACH DELETE q
               RETURN text""",
            id=question_id,
        )
    ).single()
    if record is None:
        raise NotFound(f"Question '{question_id}'")
    return record["text"]


async def delete_interviewer(session: AsyncSession, interviewer_id: str) -> str:
    """Removes the person and their links; the questions and reports stay."""
    record = await (
        await session.run(
            "MATCH (iv:Interviewer {id: $id}) WITH iv, iv.name AS name DETACH DELETE iv RETURN name",
            id=interviewer_id,
        )
    ).single()
    if record is None:
        raise NotFound(f"Interviewer '{interviewer_id}'")
    return record["name"]


async def delete_role(session: AsyncSession, role_id: str) -> str:
    """Only an empty role; its empty projects and research jobs go with it."""
    record = await (
        await session.run(
            """MATCH (r:Role {id: $id})
               OPTIONAL CALL (r) {
                   MATCH (r)-[:ASKS]->(q:Question) RETURN q
                   UNION
                   MATCH (r)-[:HAS_PROJECT]->(:Project)-[:ASKS]->(q:Question) RETURN q
               }
               WITH r, count(DISTINCT q) AS questions
               OPTIONAL MATCH (t:Tip)-[:FOR]->(r)
               RETURN r.title AS title, questions, count(t) AS tips""",
            id=role_id,
        )
    ).single()
    if record is None or record["title"] is None:
        raise NotFound(f"Role '{role_id}'")
    if record["questions"]:
        raise Conflict(f"This role still has {record['questions']} questions")
    if record["tips"]:
        raise Conflict(f"This role still has {record['tips']} Good to know entries")
    await session.run(
        """MATCH (r:Role {id: $id})
           OPTIONAL MATCH (r)-[:HAS_PROJECT]->(p:Project)
           OPTIONAL MATCH (j:ResearchJob)-[:FOR]->(r)
           WITH r, collect(DISTINCT p) + collect(DISTINCT j) AS extras
           FOREACH (x IN extras | DETACH DELETE x)
           DETACH DELETE r""",
        id=role_id,
    )
    return record["title"]


async def delete_company(session: AsyncSession, name: str) -> str:
    """Only a company without roles; its interviewers go with it."""
    record = await (
        await session.run(
            """MATCH (c:Company {name: $name})
               OPTIONAL MATCH (c)-[:HAS_ROLE]->(r:Role)
               WITH c, count(r) AS roles
               OPTIONAL MATCH (t:Tip)-[:FOR]->(c)
               WITH c, roles, count(t) AS tips
               OPTIONAL MATCH (c)-[:ASKS]->(q:Question)
               RETURN c.name AS name, roles, tips, count(q) AS questions""",
            name=name,
        )
    ).single()
    if record is None:
        raise NotFound(f"Company '{name}'")
    if record["roles"]:
        raise Conflict(f"This company still has {record['roles']} roles")
    if record["tips"]:
        raise Conflict(f"This company still has {record['tips']} Good to know entries")
    if record["questions"]:
        raise Conflict(f"This company still has {record['questions']} questions for all roles")
    await session.run(
        """MATCH (c:Company {name: $name})
           OPTIONAL MATCH (iv:Interviewer)-[:WORKS_AT]->(c)
           WITH c, collect(iv) AS people
           FOREACH (p IN people | DETACH DELETE p)
           DETACH DELETE c""",
        name=name,
    )
    return name


# ---------- Good to know ----------

LIST_TIPS = """
CALL () {
    MATCH (t:Tip)-[:FOR]->(c:Company) RETURN t, c, null AS r
    UNION
    MATCH (t:Tip)-[:FOR]->(r:Role)<-[:HAS_ROLE]-(c:Company) RETURN t, c, r
}
WITH t, c, r
WHERE ($company IS NULL OR c.name = $company) AND ($kind IS NULL OR coalesce(t.kind, 'preparation') = $kind)
  AND ($allowed IS NULL OR c.name IN $allowed)
RETURN t.id AS id, t.text AS text, coalesce(t.kind, 'preparation') AS kind, t.language AS language,
       coalesce(t.times_reported, 1) AS times_reported, c.name AS company,
       r.id AS role_id, r.title AS role_title, t.created_at AS created_at, t.updated_at AS updated_at
ORDER BY company, role_title, times_reported DESC, text
LIMIT 500
"""


async def list_tips(
    session: AsyncSession, company: str | None, kind: str | None, allowed: list[str] | None = None
) -> list[dict]:
    result = await session.run(LIST_TIPS, company=company, kind=kind, allowed=allowed)
    return [dict(r) for r in await result.data()]


async def update_tip(
    session: AsyncSession, tip_id: str, changes: dict, admin_id: str, embedding: list[float] | None, model: str | None
) -> None:
    result = await session.run(
        """MATCH (t:Tip {id: $id})
           SET t += $changes, t.updated_by = $admin, t.updated_at = datetime()
           RETURN t.id AS id""",
        id=tip_id, changes=changes, admin=admin_id,
    )
    if await result.single() is None:
        raise NotFound(f"Good to know entry '{tip_id}'")
    if embedding is not None:
        await session.run(
            """MATCH (t:Tip {id: $id})
               CALL db.create.setNodeVectorProperty(t, 'embedding', $embedding)
               SET t.embedding_model = $model""",
            id=tip_id, embedding=embedding, model=model,
        )


async def get_tip_text(session: AsyncSession, tip_id: str) -> str | None:
    record = await (await session.run("MATCH (t:Tip {id: $id}) RETURN t.text AS text", id=tip_id)).single()
    return record["text"] if record else None


async def delete_tip(session: AsyncSession, tip_id: str) -> str:
    """The entry and its reports; the text is returned for the log."""
    record = await (
        await session.run(
            """MATCH (t:Tip {id: $id})
               OPTIONAL MATCH (t)-[:HAS_REPORT]->(rep:TipReport)
               WITH t, t.text AS text, collect(rep) AS reports
               FOREACH (x IN reports | DETACH DELETE x)
               DETACH DELETE t
               RETURN text""",
            id=tip_id,
        )
    ).single()
    if record is None:
        raise NotFound(f"Good to know entry '{tip_id}'")
    return record["text"]


# ---------- Grouping questions ----------

# Where a question lives: (company key, role id or null for all roles).
_QUESTION_PLACE = """
CALL () {
    MATCH (c:Company)-[:HAS_ROLE]->(r:Role)-[:ASKS]->(q:Question {id: $id}) RETURN c, r, q
    UNION
    MATCH (c:Company)-[:HAS_ROLE]->(r:Role)-[:HAS_PROJECT]->(:Project)-[:ASKS]->(q:Question {id: $id}) RETURN c, r, q
    UNION
    MATCH (c:Company)-[:ASKS]->(q:Question {id: $id}) RETURN c, null AS r, q
}
RETURN c.name_key AS company, r.id AS role_id, q.text AS text, coalesce(q.follow_ups, []) AS follow_ups,
       q.merged_into AS merged_into
"""


async def _place(session: AsyncSession, question_id: str) -> dict | None:
    record = await (await session.run(_QUESTION_PLACE, id=question_id)).single()
    return record.data() if record else None


async def make_follow_up(session: AsyncSession, question_id: str, main_id: str, admin_id: str, max_follow_ups: int) -> None:
    """The question (and its own follow-ups) is asked after `main_id` from now on.

    It stays in the graph, marked merged_into, so interviews that already used it
    still show it, and its reports are kept; it is no longer offered or listed."""
    if question_id == main_id:
        raise Conflict("A question cannot be a follow-up of itself")
    child, main = await _place(session, question_id), await _place(session, main_id)
    if child is None or child["merged_into"]:
        raise NotFound(f"Question '{question_id}'")
    if main is None or main["merged_into"]:
        raise NotFound(f"Question '{main_id}'")
    # Same role, or the company's questions for all roles of the same company.
    same_place = child["company"] == main["company"] and (
        child["role_id"] == main["role_id"] or main["role_id"] is None
    )
    if not same_place:
        raise Conflict("Both questions must belong to the same role (or the main one to all roles of the company)")
    known = {f.strip().lower() for f in main["follow_ups"]}
    added = [t for t in [child["text"], *child["follow_ups"]] if t.strip().lower() not in known]
    if len(main["follow_ups"]) + len(added) > max_follow_ups:
        raise Conflict(f"A question can have at most {max_follow_ups} follow-ups")
    await session.run(
        """MATCH (m:Question {id: $main}), (c:Question {id: $child})
           SET m.follow_ups = coalesce(m.follow_ups, []) + $added,
               m.updated_by = $admin, m.updated_at = datetime(),
               c.merged_into = $main, c.updated_by = $admin, c.updated_at = datetime()""",
        main=main_id, child=question_id, added=added, admin=admin_id,
    )


async def use_for_all_roles(session: AsyncSession, question_id: str, admin_id: str) -> None:
    """Move a role's question to its company: asked in every role from now on.
    The question node stays the same, so earlier interviews are unchanged."""
    place = await _place(session, question_id)
    if place is None or place["merged_into"]:
        raise NotFound(f"Question '{question_id}'")
    if place["role_id"] is None:
        return  # already for all roles
    await session.run(
        """MATCH (q:Question {id: $id})<-[a:ASKS]-()
           MATCH (c:Company {name_key: $company})
           DELETE a
           MERGE (c)-[:ASKS]->(q)
           SET q.updated_by = $admin, q.updated_at = datetime()""",
        id=question_id, company=place["company"], admin=admin_id,
    )
