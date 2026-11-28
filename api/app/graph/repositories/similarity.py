"""Graph lookups for duplicate detection (companies, roles, similar questions)."""
from __future__ import annotations

from neo4j import AsyncSession

# Neo4j's vector similarity is normalised to 0..1 as (1 + cosine) / 2.
# Thresholds in this codebase use plain cosine (-1..1); convert here only.


def _to_cosine(neo4j_score: float) -> float:
    return 2 * neo4j_score - 1


async def company_names(session: AsyncSession) -> list[str]:
    result = await session.run("MATCH (c:Company) RETURN c.name AS name ORDER BY name")
    return [r["name"] for r in await result.data()]


async def role_titles(session: AsyncSession, company_name: str) -> list[dict]:
    result = await session.run(
        """MATCH (c:Company)-[:HAS_ROLE]->(r:Role) WHERE c.name = $company
           RETURN r.id AS id, r.title AS title ORDER BY title""",
        company=company_name,
    )
    return await result.data()


# Exact comparison against every question of the role (and its projects): roles
# hold at most a few hundred questions, so this is cheap and never misses a match
# the way a global approximate top-k followed by a filter could.
SIMILAR_QUESTIONS = """
UNWIND range(0, size($vectors) - 1) AS i
// One role (and its company's questions for all roles), or a whole company
// (its questions for all roles and every role's, when the question is for all roles).
MATCH (c:Company)-[:HAS_ROLE]->(r:Role)
WHERE ($role_id IS NOT NULL AND r.id = $role_id) OR ($company IS NOT NULL AND c.name = $company)
CALL (r, c) {
    MATCH (r)-[:ASKS]->(q:Question) RETURN q
    UNION
    MATCH (r)-[:HAS_PROJECT]->(:Project)-[:ASKS]->(q:Question) RETURN q
    UNION
    MATCH (c)-[:ASKS]->(q:Question) RETURN q
}
WITH DISTINCT i, q
WITH i, q, vector.similarity.cosine(q.embedding, $vectors[i]) AS score
WHERE q.embedding IS NOT NULL AND q.merged_into IS NULL
WITH i, q, score ORDER BY score DESC
WITH i, collect({id: q.id, text: q.text, code: q.code_snippet, source: q.source, score: score})[0..$k] AS top
RETURN i, top
"""


async def similar_questions(
    session: AsyncSession,
    *,
    role_id: str | None,
    vectors: list[list[float]],
    min_cosine: float,
    k: int,
    company: str | None = None,
) -> list[list[dict]]:
    """For each vector: up to k existing questions of the role (or of the whole
    company, for a question asked in all roles), most similar first."""
    if not vectors:
        return []
    result = await session.run(SIMILAR_QUESTIONS, role_id=role_id, company=company, vectors=vectors, k=k)
    by_index: dict[int, list[dict]] = {r["i"]: r["top"] for r in await result.data()}
    out: list[list[dict]] = []
    for i in range(len(vectors)):
        candidates = []
        for c in by_index.get(i, []):
            cosine = _to_cosine(c.pop("score"))
            if cosine >= min_cosine:
                candidates.append({**c, "cosine": round(cosine, 3)})
        out.append(candidates)
    return out
