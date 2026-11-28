"""GET /catalog/roles/{id}/good-to-know: company and role entries for candidates."""
from fastapi.testclient import TestClient

from app.auth import current_user
from app.graph.driver import get_neo4j_session
from app.main import app
from app.routers import catalog

ITEMS = [
    {"id": "t1", "text": "Be there 5 minutes early", "kind": "preparation", "times_reported": 3, "scope": "company"},
    {"id": "t2", "text": "Know the basics of DAX", "kind": "values", "times_reported": 1, "scope": "role"},
]


def get(monkeypatch, items):
    asked = {}

    async def for_role(_s, role_id, limit=10):
        asked.update(role_id=role_id, limit=limit)
        return items

    monkeypatch.setattr(catalog.good_to_know_repo, "for_role", for_role)
    app.dependency_overrides[get_neo4j_session] = lambda: None
    app.dependency_overrides[current_user] = lambda: None
    try:
        return TestClient(app).get("/catalog/roles/vw-bi/good-to-know").json(), asked
    finally:
        app.dependency_overrides.clear()


def test_company_and_role_entries(monkeypatch):
    body, asked = get(monkeypatch, ITEMS)
    assert body == ITEMS and asked == {"role_id": "vw-bi", "limit": 10}


def test_no_entries(monkeypatch):
    assert get(monkeypatch, [])[0] == []


def test_needs_sign_in():
    assert TestClient(app).get("/catalog/roles/vw-bi/good-to-know").status_code == 401
