"""Progress: numbers come only from the caller's reports, with the agreed scoring rules."""
import json
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.auth import current_user
from app.graph.driver import get_neo4j_session
from app.main import app
from app.routers import progress
from app.schemas.user import UserOut
from app.services.progress import compute

ANNA = UserOut(id="anna", email="a@x.com", name="Anna", role="user", status="active")
DAY = datetime(2026, 10, 1, tzinfo=timezone.utc)


def question(qid, relevance, quality, asked=True):
    return {"question_id": qid, "asked": asked, "relevance": relevance, "quality": quality, "position": 1,
            "question_text": f"Question {qid}", "answer_summary": "", "strengths": [], "gaps": [],
            "better_answer_hint": ""}


def report(overall, questions, intro=3, delivery=3, own_questions=3):
    return json.dumps({
        "session_id": "x", "generated_at": DAY.isoformat(), "model": "gpt-4o-mini", "language": "en",
        "metrics": {"candidate_turns": 1, "candidate_words": 1, "candidate_speaking_ms": 1, "long_pauses": 0,
                    "fragmented_turns": 0, "filler_count": 0, "dont_know_count": 0},
        "feedback": {"overall_score": overall, "summary": "", "strengths": [], "improvements": [],
                     "introduction": {"score": intro, "feedback": ""},
                     "delivery": {"score": delivery, "observations": []},
                     "candidate_questions": {"score": own_questions, "feedback": ""},
                     "questions": questions},
    })


def row(sid, day, feedback_json, types):
    return {"session_id": sid, "started_at": DAY + timedelta(days=day), "company_name": "BMW",
            "feedback_json": feedback_json, "types": types}


def test_counts_only_asked_questions_by_type():
    p = compute([row("s1", 0, report(3, [question("t1", 2, 3), question("t2", 3, 3), question("t3", 2, 2),
                                         question("b1", 4, 4), question("b2", None, None, asked=False)]),
                     {"t1": "technical", "t2": "technical", "t3": "technical", "b1": "behavioral",
                      "b2": "behavioral"})])
    assert (p.interviews, p.questions_answered) == (1, 4)
    by = {t.type: t for t in p.by_type}
    assert by["technical"].answered == 3 and by["behavioral"].answered == 1
    assert by["case"].answered == 0 and by["case"].score is None  # no data, not zero
    assert "other" not in by
    assert by["technical"].relevance == 2.3 and by["technical"].quality == 2.7
    assert p.weakest_type == "technical"
    assert not p.reliable


def test_tie_goes_to_type_with_more_answers_and_unknown_is_other():
    p = compute([row("s1", 0, report(3, [question("a", 3, 3), question("b", 3, 3), question("c", 3, 3),
                                         question("d", 3, 3)]),
                     {"a": "case", "b": "behavioral", "c": "behavioral", "d": None})])
    assert p.weakest_type == "behavioral"
    assert [t.type for t in p.by_type][-1] == "other"


def test_phases_skip_missing_scores_trend_and_lowest():
    rows = [
        row("old", 0, report(2, [question("a", 1, 2)], own_questions=None), {"a": "technical"}),
        row("broken", 1, "{not json", {}),
        row("new", 2, report(4, [question("b", 1, 2), question("c", 5, 5), question("d", 3, 2)], own_questions=5),
            {"b": "technical", "c": "behavioral", "d": "case"}),
        row("newest", 3, report(5, [], intro=5, delivery=4), {}),
    ]
    p = compute(rows)
    assert p.interviews == 3 and p.reliable  # unreadable report skipped
    assert [t.overall_score for t in p.trend] == [2, 4, 5]
    assert p.phases.candidate_questions == 4.0 and p.phases.introduction == 3.7 and p.phases.delivery == 3.3
    # 1.5, 1.5 (tie: newer interview first), then 2.5
    assert [(w.session_id, w.question_text) for w in p.lowest] == [
        ("new", "Question b"), ("old", "Question a"), ("new", "Question d")]


def test_no_reports():
    p = compute([])
    assert p.interviews == 0 and p.weakest_type is None and p.lowest == [] and p.phases.delivery is None


@pytest.fixture
def client(monkeypatch):
    seen = []

    async def reported_interviews(_s, user_id):
        seen.append(user_id)
        return []

    monkeypatch.setattr(progress.repo, "reported_interviews", reported_interviews)
    app.dependency_overrides[get_neo4j_session] = lambda: object()
    app.dependency_overrides[current_user] = lambda: ANNA
    yield TestClient(app), seen
    app.dependency_overrides.clear()


def test_endpoint_reads_only_the_callers_interviews(client):
    c, seen = client
    assert c.get("/progress").json()["interviews"] == 0
    assert seen == ["anna"]
