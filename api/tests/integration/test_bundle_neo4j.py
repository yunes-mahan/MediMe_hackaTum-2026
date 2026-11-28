"""save_bundle against a local Neo4j: several roles, Good to know, all or nothing."""
import uuid

import pytest

from app.graph.repositories import contribute as repo
from app.graph.repositories.contribute import PreparedGroup, PreparedTip
from app.schemas.contribute import BundleIn

VECTOR = [1.0] + [0.0] * 1023


def _group(n_questions: int = 1, tips: list[PreparedTip] | None = None) -> PreparedGroup:
    return PreparedGroup(vectors=[VECTOR] * n_questions, scopes=[None] * n_questions, role_family=None, tips=tips or [])


def _tip(text: str, merge_into: str | None = None) -> PreparedTip:
    return PreparedTip(text=text, kind="preparation", language="en", vector=None if merge_into else VECTOR, merge_into=merge_into)


async def _cleanup(session, company):
    # Only what this test created: its company, roles, questions, reports and entries.
    await session.run(
        """MATCH (c:Company {name: $company})
           OPTIONAL MATCH (c)-[:HAS_ROLE]->(r:Role)
           OPTIONAL MATCH (r)-[:ASKS]->(q:Question)
           OPTIONAL MATCH (q)-[:HAS_REPORT]->(rep:Report)
           OPTIONAL MATCH (t:Tip)-[:FOR]->(scope) WHERE scope = c OR scope = r
           OPTIONAL MATCH (t)-[:HAS_REPORT]->(tr:TipReport)
           DETACH DELETE rep, q, tr, t, r, c""",
        company=company,
    )


def test_two_roles_tips_and_language(with_session):
    company = f"Test Co {uuid.uuid4().hex[:6]}"
    body = BundleIn(
        company={"new": {"name": company}},
        roles=[
            {"role": {"new": {"title": "BI Consultant"}},
             "questions": [{"text": "Wie unterscheidet sich Power BI von Databricks?", "type": "technical",
                            "language": "de", "answer_tip": "Kurz die Stärken beider nennen"}]},
            {"role": {"new": {"title": "Data Engineer"}},
             "questions": [{"text": "How does a data pipeline look like?", "type": "technical"}]},
        ],
        company_tips=[{"text": "Be there 5 minutes early"}],
        interview_language="de",
    )

    async def run(session):
        try:
            result = await repo.save_bundle(
                session, body, "test-user",
                [_group(tips=[_tip("Know DAX basics")]), _group()],
                [_tip("Be there 5 minutes early"), _tip("be there 5 minutes  EARLY")],  # exact repeat
            )
            assert [g.role.name for g in result.roles] == ["BI Consultant", "Data Engineer"]
            assert (result.tips_added, result.tips_merged) == (2, 1)
            row = await (await session.run(
                """MATCH (c:Company {name: $company})-[:HAS_ROLE]->(r:Role {title: 'BI Consultant'})-[:ASKS]->(q)
                   MATCH (q)-[:HAS_REPORT]->(rep:Report)
                   MATCH (c)<-[:FOR]-(t:Tip)
                   RETURN r.language AS lang, q.language AS q_lang, rep.answer_tip AS tip, t.times_reported AS times""",
                company=company,
            )).single()
            assert (row["lang"], row["q_lang"], row["tip"], row["times"]) == ("de", "de", "Kurz die Stärken beider nennen", 2)
        finally:
            await _cleanup(session, company)

    with_session(run)


def test_failing_second_group_saves_nothing(with_session):
    company = f"Test Co {uuid.uuid4().hex[:6]}"
    body = BundleIn(
        company={"new": {"name": company}},
        roles=[
            {"role": {"new": {"title": "BI Consultant"}}, "questions": [{"text": "What is DAX used for?", "type": "technical"}]},
            {"role": {"existing_id": "does-not-exist"}, "questions": [{"text": "What is a pipeline?", "type": "technical"}]},
        ],
    )

    async def run(session):
        try:
            with pytest.raises(repo.Invalid):
                await repo.save_bundle(session, body, "test-user", [_group(), _group()], [])
            row = await (await session.run("MATCH (c:Company {name: $company}) RETURN count(c) AS n", company=company)).single()
            assert row["n"] == 0
        finally:
            await _cleanup(session, company)

    with_session(run)
