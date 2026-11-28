"""Admin: make a question a follow-up of another, or use it for all roles of the company."""
import asyncio

import pytest
from fastapi.testclient import TestClient

from app.auth import current_user
from app.graph.driver import get_neo4j_session
from app.graph.repositories import knowledge_admin as repo
from app.main import app
from app.schemas.user import UserOut

PLACES = {
    "dash": {"company": "volkswagen", "role_id": "vw-bi", "text": "Hast du schon einmal Dashboards gebaut?", "follow_ups": [], "merged_into": None},
    "wichtig": {"company": "volkswagen", "role_id": "vw-bi", "text": "Was ist bei Dashboards wichtig?", "follow_ups": [], "merged_into": None},
    "aws": {"company": "volkswagen", "role_id": "vw-aws", "text": "Was ist Observability?", "follow_ups": [], "merged_into": None},
    "reply": {"company": "volkswagen", "role_id": None, "text": "Wie lange bist du schon bei Reply?", "follow_ups": [], "merged_into": None},
}


class FakeSession:
    def __init__(self):
        self.writes = []

    async def run(self, query, **params):
        self.writes.append(params)


def follow_up(monkeypatch, child, main):
    async def place(_s, qid):
        return PLACES.get(qid)

    monkeypatch.setattr(repo, "_place", place)
    s = FakeSession()
    asyncio.run(repo.make_follow_up(s, child, main, "admin", 5))
    return s.writes


def test_same_role_becomes_follow_up_and_is_hidden(monkeypatch):
    [write] = follow_up(monkeypatch, "wichtig", "dash")
    assert write["added"] == ["Was ist bei Dashboards wichtig?"] and write["child"] == "wichtig"


def test_role_question_can_follow_a_company_question(monkeypatch):
    assert follow_up(monkeypatch, "dash", "reply")


@pytest.mark.parametrize(("child", "main", "error"), [
    ("aws", "dash", repo.Conflict),  # other role
    ("dash", "dash", repo.Conflict),  # itself
    ("missing", "dash", repo.NotFound),
])
def test_refused(monkeypatch, child, main, error):
    with pytest.raises(error):
        follow_up(monkeypatch, child, main)


def test_endpoints_are_admin_only_and_map_errors(monkeypatch):
    calls = []

    class Tx:
        async def execute_write(self, fn):
            return await fn(None)

    async def make(_tx, qid, main, admin, max_f):
        if main == "other-role":
            raise repo.Conflict("Both questions must belong to the same role")
        calls.append(("follow", qid, main))

    async def all_roles(_tx, qid, admin):
        calls.append(("all", qid))

    async def old_values(*_a):
        return {"text": "Was ist bei Dashboards wichtig?"}

    from app.routers import knowledge_admin

    monkeypatch.setattr(knowledge_admin, "_old", old_values)
    monkeypatch.setattr(repo, "make_follow_up", make)
    monkeypatch.setattr(repo, "use_for_all_roles", all_roles)
    who = {"user": UserOut(id="a", email="a@x.com", name="A", role="admin", status="active")}
    app.dependency_overrides[get_neo4j_session] = lambda: Tx()
    app.dependency_overrides[current_user] = lambda: who["user"]
    c = TestClient(app)
    try:
        assert c.post("/admin/knowledge/questions/wichtig/follow-up-of", json={"main_id": "dash"}).status_code == 204
        assert c.post("/admin/knowledge/questions/x/follow-up-of", json={"main_id": "other-role"}).status_code == 409
        assert c.post("/admin/knowledge/questions/reply/all-roles").status_code == 204
        who["user"] = UserOut(id="u", email="u@x.com", name="U", role="user", status="active")
        assert c.post("/admin/knowledge/questions/reply/all-roles").status_code == 403
    finally:
        app.dependency_overrides.clear()
    assert calls == [("follow", "wichtig", "dash"), ("all", "reply")]
