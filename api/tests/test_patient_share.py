"""Share with a tutor: one kind of grade per review; the purpose decides which."""
import pytest
from pydantic import ValidationError

from app.routers.patient_share import ReviewIn


def test_review_needs_exactly_one_grade():
    assert ReviewIn(feedback="Good", rating=4).rating == 4
    assert ReviewIn(feedback="Good", exam_score=75).exam_score == 75
    for bad in ({"feedback": "x"}, {"feedback": "x", "rating": 4, "exam_score": 80},
                {"feedback": "x", "exam_score": 101}, {"feedback": "", "rating": 3}):
        with pytest.raises(ValidationError):
            ReviewIn(**bad)


def test_reviews_list_serialises_repository_rows(monkeypatch):
    """Rows as the repository returns them (the request has no reviewer name)."""
    from datetime import datetime, timezone

    from fastapi.testclient import TestClient

    from app.auth import current_user
    from app.graph.driver import get_neo4j_session
    from app.main import app
    from app.routers import patient_share as router
    from app.schemas.user import UserOut

    now = datetime.now(timezone.utc)

    async def list_reviews(_s, me):
        return [{"session_id": "s1", "student_name": "Sam", "case_id": "c1", "case_title": "Case", "patient_name": "Pat", "started_at": now, "ai_score": None,
                 "request": {"id": "r1", "status": "open", "purpose": "exam", "rating": None, "exam_score": None,
                             "feedback": None, "created_at": now, "answered_at": None, "reviewer_id": "t"}}]

    monkeypatch.setattr(router.repo, "list_reviews", list_reviews)
    app.dependency_overrides[get_neo4j_session] = lambda: None
    app.dependency_overrides[current_user] = lambda: UserOut(id="t", email=None, name="T", role="tutor", status="active")
    try:
        r = TestClient(app).get("/reviews")
        assert r.status_code == 200 and r.json()[0]["request"]["purpose"] == "exam"
    finally:
        app.dependency_overrides.clear()
