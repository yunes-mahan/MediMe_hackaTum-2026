"""Practice: the practice set (10, topped up) or every question of the role to read."""
from fastapi.testclient import TestClient

from app.auth import current_user
from app.graph.driver import get_neo4j_session
from app.main import app
from app.routers import catalog
from app.schemas.user import UserOut


def call(monkeypatch, query):
    seen = {}

    async def role_context(_s, role_id, project_id):
        return {"role_title": "BI", "company_name": "Volkswagen"}

    async def fallback(_s, **kw):
        seen["fallback"] = kw
        return []

    async def own(_s, **kw):
        seen["own"] = kw
        return []

    async def counts(_s, role_id):
        return {"own": 23}

    monkeypatch.setattr(catalog.role_repo, "fetch_role_context", role_context)
    monkeypatch.setattr(catalog.session_repo, "fetch_questions_with_fallback", fallback)
    monkeypatch.setattr(catalog.session_repo, "fetch_session_questions", own)
    monkeypatch.setattr(catalog.availability_repo, "for_existing_role", counts)
    app.dependency_overrides[get_neo4j_session] = lambda: None
    app.dependency_overrides[current_user] = lambda: UserOut(id="u", email="u@x.com", name="U", role="user", status="active")
    try:
        body = TestClient(app).get(f"/catalog/roles/vw-bi/questions{query}").json()
    finally:
        app.dependency_overrides.clear()
    return body, seen


def test_practice_set_is_ten_with_total(monkeypatch):
    body, seen = call(monkeypatch, "")
    assert body["total_own"] == 23 and seen["fallback"]["limit"] == 10 and "own" not in seen


def test_all_reads_every_own_question_without_borrowing(monkeypatch):
    body, seen = call(monkeypatch, "?all=true")
    assert body["total_own"] == 23 and "fallback" not in seen
    assert seen["own"]["limit"] == 200 and seen["own"]["all_projects"] is True and seen["own"]["project_id"] is None
