"""Knowledge dashboard: admins only; graph needs exactly one scope."""
import pytest
from fastapi.testclient import TestClient

from app.auth import current_user
from app.graph.driver import get_neo4j_session
from app.main import app
from app.routers import knowledge_admin
from app.schemas.user import UserOut

ADMIN = UserOut(id="a", email="a@x.com", name="Ada", role="admin", status="active")
USER = UserOut(id="u", email="u@x.com", name="Uli", role="user", status="active")


@pytest.fixture
def client(monkeypatch):
    async def overview(_s, allowed=None):
        return {"industries": 1, "companies": 2, "roles": 3, "interviewers": 1, "questions": 5,
                "questions_by_source": {"web": 5}, "questions_by_type": {"case": 5}}

    async def graph(_s, *, company=None, industry=None, allowed=None):
        return {"nodes": [], "edges": [], "truncated": False, "total_nodes": 0}

    monkeypatch.setattr(knowledge_admin.repo, "overview", overview)
    monkeypatch.setattr(knowledge_admin.repo, "graph", graph)
    app.dependency_overrides[get_neo4j_session] = lambda: None
    who = {"user": ADMIN}
    app.dependency_overrides[current_user] = lambda: who["user"]
    yield TestClient(app), who
    app.dependency_overrides.clear()


def test_normal_users_get_403(client):
    c, who = client
    who["user"] = USER
    for path in ("/admin/knowledge/overview", "/admin/knowledge/questions", "/admin/knowledge/companies",
                 "/admin/knowledge/roles", "/admin/knowledge/interviewers", "/admin/knowledge/graph?company=X"):
        assert c.get(path).status_code == 403, path


def test_admin_sees_overview(client):
    c, _ = client
    assert c.get("/admin/knowledge/overview").json()["questions"] == 5


def test_graph_needs_exactly_one_scope(client):
    c, _ = client
    assert c.get("/admin/knowledge/graph").status_code == 400
    assert c.get("/admin/knowledge/graph?company=A&industry=B").status_code == 400
    assert c.get("/admin/knowledge/graph?company=Airbus").status_code == 200


def test_invalid_filter_values_are_refused(client):
    c, _ = client
    assert c.get("/admin/knowledge/questions?type=nonsense").status_code == 422


def test_edit_validation_matches_contributing():
    from pydantic import ValidationError

    from app.schemas.knowledge_admin import CompanyEdit, QuestionEdit

    QuestionEdit(text="How would you design a pipeline?", type="system_design", follow_ups=["And at scale?"])
    for bad in ({"text": "short"}, {"type": "nonsense"}, {"difficulty": 6},
                {"follow_ups": ["one more?"] * 6}, {"borrow_scope": "everywhere"}, {"unknown": 1}):
        with pytest.raises(ValidationError):
            QuestionEdit(**bad)
    with pytest.raises(ValidationError):
        CompanyEdit(website="not a url")


def test_errors_are_mapped(client, monkeypatch):
    c, _ = client

    async def delete_role(_tx, key):
        raise knowledge_admin.repo.Conflict("This role still has 3 questions")

    class FakeSession:
        async def execute_write(self, fn):
            return await fn(None)

    monkeypatch.setattr(knowledge_admin.repo, "delete_role", delete_role)
    app.dependency_overrides[get_neo4j_session] = lambda: FakeSession()
    r = c.delete("/admin/knowledge/roles/r1")
    assert r.status_code == 409 and r.json()["detail"] == "This role still has 3 questions"


class FakeSession:
    async def execute_write(self, fn):
        return await fn(None)


def test_good_to_know_admin(monkeypatch, no_database_for_admin_checks):
    calls = []

    async def list_tips(_s, company, kind, allowed=None):
        calls.append(("list", company, kind))
        return [{"id": "t1", "text": "Be there 5 minutes early", "kind": "preparation", "language": "en",
                 "times_reported": 2, "company": "Volkswagen", "role_id": None, "role_title": None,
                 "created_at": None, "updated_at": None}]

    async def get_tip_text(_s, tip_id):
        return "Be there 5 minutes early"

    async def update_tip(_tx, tip_id, changes, admin_id, embedding, model):
        calls.append(("update", tip_id, changes, admin_id, embedding is not None))

    async def delete_tip(_tx, tip_id):
        return "Be there 5 minutes early"

    async def embed(_client, texts):
        return [[1.0] for _ in texts]

    async def old_values(*_a):
        return {"kind": "preparation", "text": "Be there 5 minutes early"}

    monkeypatch.setattr(knowledge_admin, "_old", old_values)
    monkeypatch.setattr(knowledge_admin.repo, "list_tips", list_tips)
    monkeypatch.setattr(knowledge_admin.repo, "get_tip_text", get_tip_text)
    monkeypatch.setattr(knowledge_admin.repo, "update_tip", update_tip)
    monkeypatch.setattr(knowledge_admin.repo, "delete_tip", delete_tip)
    monkeypatch.setattr(knowledge_admin, "embed", embed)
    monkeypatch.setattr(knowledge_admin, "get_azure_openai_client", lambda: None)
    app.dependency_overrides[get_neo4j_session] = lambda: FakeSession()
    who = {"user": ADMIN}
    app.dependency_overrides[current_user] = lambda: who["user"]
    c = TestClient(app)
    try:
        assert c.get("/admin/knowledge/good-to-know?company=Volkswagen&kind=preparation").json()[0]["times_reported"] == 2
        assert c.get("/admin/knowledge/good-to-know?kind=gossip").status_code == 422
        assert c.patch("/admin/knowledge/good-to-know/t1", json={"kind": "format"}).status_code == 204
        assert c.patch("/admin/knowledge/good-to-know/t1", json={"text": "Arrive 5 minutes early"}).status_code == 204
        assert c.patch("/admin/knowledge/good-to-know/t1", json={"text": "x"}).status_code == 422
        assert c.delete("/admin/knowledge/good-to-know/t1").status_code == 204
        logged = [(e["action"], e["item_id"]) for e in no_database_for_admin_checks]
        assert logged == [("tip.edit", "t1"), ("tip.edit", "t1"), ("tip.delete", "t1")]
        assert no_database_for_admin_checks[0]["changes"] == {"kind": ["preparation", "format"]}
        who["user"] = USER
        assert c.get("/admin/knowledge/good-to-know").status_code == 403
        assert c.delete("/admin/knowledge/good-to-know/t1").status_code == 403
    finally:
        app.dependency_overrides.clear()
    assert calls == [
        ("list", "Volkswagen", "preparation"),
        ("update", "t1", {"kind": "format"}, "a", False),  # no new fingerprint for a kind change
        ("update", "t1", {"text": "Arrive 5 minutes early"}, "a", True),
    ]
