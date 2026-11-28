"""Good to know (Tip nodes): reads for duplicate checks, candidates and admins."""
from __future__ import annotations

from neo4j import AsyncSession

SCOPE_TIP_VECTORS = """
CALL () {
    MATCH (c:Company {name_key: $scope_key}) WHERE $scope_label = 'Company' RETURN c AS scope
    UNION
    MATCH (r:Role {id: $scope_key}) WHERE $scope_label = 'Role' RETURN r AS scope
}
MATCH (scope)<-[:FOR]-(t:Tip)
RETURN t.id AS id, t.text AS text, t.embedding AS vector
"""


async def tips_with_vectors(session: AsyncSession, scope_label: str, scope_key: str) -> list[dict]:
    """Entries of one company (scope_key = name key) or role (id), with their fingerprints."""
    result = await session.run(SCOPE_TIP_VECTORS, scope_label=scope_label, scope_key=scope_key)
    return [dict(r) for r in await result.data()]


FOR_ROLE = """
MATCH (c:Company)-[:HAS_ROLE]->(r:Role {id: $role_id})
CALL (c, r) {
    MATCH (t:Tip)-[:FOR]->(c) RETURN t, 'company' AS scope
    UNION
    MATCH (t:Tip)-[:FOR]->(r) RETURN t, 'role' AS scope
}
RETURN t.id AS id, t.text AS text, coalesce(t.kind, 'preparation') AS kind,
       coalesce(t.times_reported, 1) AS times_reported, scope
// Equally often reported: the role's own entries first, they are the most specific.
ORDER BY times_reported DESC, scope = 'role' DESC, t.created_at DESC
LIMIT toInteger($limit)
"""


async def for_role(session: AsyncSession, role_id: str, limit: int = 10) -> list[dict]:
    """The company's and the role's entries, most reported first."""
    result = await session.run(FOR_ROLE, role_id=role_id, limit=limit)
    return [dict(r) for r in await result.data()]


ANSWER_TIPS = """
UNWIND $question_ids AS qid
MATCH (q:Question {id: qid})-[:HAS_REPORT]->(rep:Report)
WHERE rep.answer_tip IS NOT NULL
WITH qid, rep ORDER BY rep.created_at DESC
WITH qid, collect(rep.answer_tip)[0..toInteger($per_question)] AS tips
RETURN qid, tips
"""


async def answer_tips(session: AsyncSession, question_ids: list[str], per_question: int = 3) -> dict[str, list[str]]:
    """Colleagues' advice on how to answer each question, newest first."""
    if not question_ids:
        return {}
    result = await session.run(ANSWER_TIPS, question_ids=question_ids, per_question=per_question)
    return {r["qid"]: r["tips"] for r in await result.data()}


async def company_values(session: AsyncSession, role_id: str) -> list[str]:
    """Entries of kind "values" for the role and its company: what they care about."""
    return [i["text"] for i in await for_role(session, role_id) if i["kind"] == "values"]
