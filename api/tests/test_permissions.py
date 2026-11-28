"""Permissions per account: role fallback, company scope, enforcement on every admin route."""
import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from app.auth import current_user
from app.graph.driver import get_neo4j_session
from app.graph.repositories import ownership
from app.main import app
from app.routers import knowledge_admin, videos
from app.schemas.user import ALL_PERMISSIONS, PermissionsIn, UserOut


def account(**kw) -> UserOut:
    return UserOut(id=kw.pop("id", "u"), email="u@x.com", name="U", role=kw.pop("role", "user"), status="active", **kw)


VW_EDITOR = account(company_permissions={"Volkswagen": ["knowledge.edit", "videos.add"]})


def test_old_role_maps_to_permissions_until_migrated():
    assert account(role="admin").permissions == list(ALL_PERMISSIONS)
    assert account(role="user").permissions == []
    assert account(role="admin", permissions=["maintenance"]).permissions == ["maintenance"]  # explicit wins


def test_company_scope():
    assert VW_EDITOR.can("knowledge.edit", "Volkswagen")
    assert not VW_EDITOR.can("knowledge.edit", "BMW")
    assert not VW_EDITOR.can("knowledge.edit")  # not for all companies, nor items of no company
    assert not VW_EDITOR.can("knowledge.delete", "Volkswagen")
    assert VW_EDITOR.companies("knowledge.edit", "knowledge.delete") == ["Volkswagen"]
    assert account(permissions=["knowledge.edit"]).companies("knowledge.edit") is None  # all
    assert VW_EDITOR.can_any("videos.add") and not VW_EDITOR.can_any("videos.remove")


def test_only_video_and_knowledge_can_be_scoped():
    with pytest.raises(ValueError):
        PermissionsIn(company_permissions={"Volkswagen": ["maintenance"]})


# ---------- every admin route checks a permission ----------

PUBLIC_TO_SIGNED_IN = {"/videos", "/videos/{video_id}/play"}


def _has_permission_check(route: APIRoute) -> bool:
    deps = list(route.dependant.dependencies)
    while deps:
        dep = deps.pop()
        if getattr(dep.call, "permission", None) or getattr(dep.call, "__name__", "") == "ensure":
            return True
        deps.extend(dep.dependencies)
    return False


def test_every_admin_route_checks_a_permission():
    """A route that checks only inside its body (ensure) must say so in ENSURE_IN_BODY."""
    ensure_in_body = {
        # Item routes: the company is only known after loading the item.
        ("PATCH", "/admin/knowledge/questions/{question_id}"), ("PATCH", "/admin/knowledge/companies/{name}"),
        ("PATCH", "/admin/knowledge/roles/{role_id}"), ("PATCH", "/admin/knowledge/interviewers/{interviewer_id}"),
        ("DELETE", "/admin/knowledge/questions/{question_id}"), ("DELETE", "/admin/knowledge/interviewers/{interviewer_id}"),
        ("DELETE", "/admin/knowledge/roles/{role_id}"), ("DELETE", "/admin/knowledge/companies/{name}"),
        ("POST", "/admin/knowledge/questions/{question_id}/follow-up-of"),
        ("POST", "/admin/knowledge/questions/{question_id}/all-roles"),
        ("PATCH", "/admin/knowledge/good-to-know/{tip_id}"), ("DELETE", "/admin/knowledge/good-to-know/{tip_id}"),
        ("POST", "/admin/videos"), ("POST", "/admin/videos/{video_id}/complete"),
        ("POST", "/admin/videos/{video_id}/poster"), ("POST", "/admin/videos/{video_id}/poster/complete"),
        ("DELETE", "/admin/videos/{video_id}"),
    }
    missing = []
    for route in app.routes:
        if not isinstance(route, APIRoute) or not route.path.startswith("/admin"):
            continue
        for method in route.methods:
            if (method, route.path) in ensure_in_body:
                continue
            if not _has_permission_check(route):
                missing.append(f"{method} {route.path}")
    assert missing == []


# ---------- editor for one company ----------


@pytest.fixture
def as_vw_editor(monkeypatch):
    async def company_of(_s, kind, key):
        if key.startswith("missing"):
            raise ownership.NotFound(key)
        return "Volkswagen" if key.startswith("vw") else ("BMW" if key.startswith("bmw") else None)

    async def update_question(*_a, **_k):
        return None

    async def get_question_for_edit(_s, qid):
        return {"text": "Old text here", "image_description": None, "code_snippet": None}

    async def old_values(*_a):
        return {"type": "technical"}

    async def list_questions(_s, **kw):
        seen["allowed"] = kw["allowed"]
        return [], 0

    seen = {}
    monkeypatch.setattr(ownership, "company_of", company_of)
    monkeypatch.setattr(knowledge_admin.repo, "update_question", update_question)
    monkeypatch.setattr(knowledge_admin.repo, "get_question_for_edit", get_question_for_edit)
    monkeypatch.setattr(knowledge_admin.repo, "list_questions", list_questions)
    monkeypatch.setattr(knowledge_admin, "_old", old_values)

    class Tx:
        async def execute_write(self, fn):
            return await fn(None)

    app.dependency_overrides[get_neo4j_session] = lambda: Tx()
    app.dependency_overrides[current_user] = lambda: VW_EDITOR
    yield TestClient(app), seen
    app.dependency_overrides.clear()


def test_editor_edits_only_their_company(as_vw_editor, no_database_for_admin_checks):
    c, _ = as_vw_editor
    assert c.patch("/admin/knowledge/questions/vw-q1", json={"type": "case"}).status_code == 204
    assert c.patch("/admin/knowledge/questions/bmw-q1", json={"type": "case"}).status_code == 403
    assert c.patch("/admin/knowledge/questions/missing-q", json={"type": "case"}).status_code == 404
    assert c.delete("/admin/knowledge/questions/vw-q1").status_code == 403  # no Delete knowledge
    assert [(e["action"], e["company"]) for e in no_database_for_admin_checks] == [("question.edit", "Volkswagen")]


def test_editor_lists_only_their_company(as_vw_editor):
    c, seen = as_vw_editor
    assert c.get("/admin/knowledge/questions").status_code == 200
    assert seen["allowed"] == ["Volkswagen"]
    assert c.get("/admin/users").status_code == 403
    assert c.get("/admin/maintenance/cleanup").status_code == 403
    assert c.get("/admin/activity").status_code == 403


def test_editor_adds_videos_only_for_their_company(as_vw_editor, monkeypatch):
    c, _ = as_vw_editor

    async def create_pending(*_a, **_k):
        return True

    async def link(*_a, **_k):
        return "https://blob/x?sas"

    monkeypatch.setattr(videos.repo, "create_pending", create_pending)
    monkeypatch.setattr(videos.guide_videos, "upload_link", link)
    new = {"title": "VW tips", "duration_s": 5, "width": 960, "height": 540, "size_bytes": 10,
           "content_type": "video/mp4", "poster_type": "image/jpeg", "consent": True}
    assert c.post("/admin/videos", json={**new, "company": "Volkswagen"}).status_code == 201
    assert c.post("/admin/videos", json={**new, "company": "BMW"}).status_code == 403
    assert c.post("/admin/videos", json=new).status_code == 403  # general video needs all companies
    assert c.delete("/admin/videos/vw-video").status_code == 403  # no Remove videos
