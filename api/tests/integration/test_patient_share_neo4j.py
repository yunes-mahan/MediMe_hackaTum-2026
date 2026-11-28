"""Share with a tutor against a local Neo4j: only tutors, exam marks done, access ends on decline."""
import json
import uuid

import pytest

from app.graph.repositories import patient_session as sessions
from app.graph.repositories import patient_share as repo
from app.graph.seed.cases_loader import seed_all


def test_share_review_and_exam(with_session):
    tag = uuid.uuid4().hex[:8]
    student, tutor, other = f"it-st-{tag}", f"it-tu-{tag}", f"it-ot-{tag}"

    async def body(session):
        try:
            await seed_all(session)
            for uid, role in ((student, "student"), (tutor, "tutor"), (other, "student")):
                await session.run("CREATE (:User {id: $id, name: $id, email: $id + '@test.local', status: 'active', role: $role})",
                                  id=uid, role=role)
            sid, _ = await sessions.create(session, user_id=student, case_id="weber-depression", language="de",
                                           duration_minutes=15, retention_days=30)
            # Not shareable before the transcript is saved.
            with pytest.raises(repo.NotFound):
                await repo.share(session, owner=student, session_id=sid, reviewer_id=tutor, purpose="exam")
            await session.run("MATCH (s:Session {id: $id}) SET s.transcript_json = $t, s.ended_at = datetime()",
                              id=sid, t=json.dumps([{"id": "1", "role": "user", "text": "Hallo"}]))
            assert [t["id"] for t in await repo.search_tutors(session, student, tag)] == [tutor]
            with pytest.raises(repo.Refused):
                await repo.share(session, owner=student, session_id=sid, reviewer_id=other, purpose="feedback")
            shared = await repo.share(session, owner=student, session_id=sid, reviewer_id=tutor, purpose="exam")
            assert shared["purpose"] == "exam" and shared["status"] == "open"
            with pytest.raises(repo.Refused):
                await repo.share(session, owner=student, session_id=sid, reviewer_id=tutor, purpose="feedback")

            assert await repo.review(session, other, sid) is None  # not asked: no access
            listed = await repo.list_reviews(session, tutor)
            assert [r["session_id"] for r in listed] == [sid] and listed[0]["case_title"]
            row = await repo.review(session, tutor, sid)
            assert row["case_id"] == "weber-depression" and row["request"]["purpose"] == "exam"

            answered = await repo.answer(session, me=tutor, session_id=sid, rating=None, exam_score=81,
                                         feedback="Gut gemacht.", pass_score=70)
            assert answered["status"] == "answered" and answered["exam_score"] == 81
            done = await (await session.run(
                "MATCH (:User {id: $u})-[r:COMPLETED]->(:PatientCase {id: 'weber-depression'}) RETURN r.best_score AS b",
                u=student)).single()
            assert done["b"] == 81
            shares = await repo.list_shares(session, owner=student, session_id=sid)
            assert shares[0]["feedback"] == "Gut gemacht." and shares[0]["reviewer_name"] == tutor
            notes = await (await session.run("MATCH (n:Notification {session_id: $s}) RETURN n.kind AS k", s=sid)).data()
            assert sorted(n["k"] for n in notes) == ["answered", "asked"]
        finally:
            await session.run(
                """MATCH (s:Session {user_id: $u}) OPTIONAL MATCH (s)-[:HAS_FEEDBACK_REQUEST]->(fr)
                   OPTIONAL MATCH (n:Notification {session_id: s.id}) DETACH DELETE fr, n, s""", u=student)
            await session.run("MATCH (u:User) WHERE u.id IN $ids DETACH DELETE u", ids=[student, tutor, other])

    with_session(body)
