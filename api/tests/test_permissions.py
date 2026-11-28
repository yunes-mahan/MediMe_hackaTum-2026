"""Permissions per account: role fallback, global grants, enforcement on every admin route."""
import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from app.auth import current_user
from app.graph.driver import get_neo4j_session
from app.main import app
from app.routers import videos
from app.schemas.user import ALL_PERMISSIONS, PermissionsIn, UserOut


def account(**kw) -> UserOut:
    return UserOut(id=kw.pop("id", "u"), email="u@x.com", name="U", role=kw.pop("role", "student"), status="active", **kw)


def test_admin_role_always_has_every_permission():
    assert account(role="admin").permissions == list(ALL_PERMISSIONS)
    assert account(role="admin", permissions=["maintenance"]).permissions == list(ALL_PERMISSIONS)
    assert account(role="user").permissions == [] and account(role="user").role == "student"
    assert account(role="tutor", permissions=["maintenance"]).permissions == ["maintenance"]


def test_grants_are_global():
    tutor = account(role="tutor", permissions=["videos.add"])
    assert tutor.can("videos.add") and not tutor.can("videos.remove")
    assert tutor.can_any("videos.add", "videos.remove") and not tutor.can_any("maintenance")


def test_permissions_in_are_sorted_and_unique():
    assert PermissionsIn(permissions=["videos.remove", "videos.add", "videos.add"]).permissions == [
        "videos.add", "videos.remove"
    ]
    with pytest.raises(ValueError):
        PermissionsIn(permissions=["questions.edit"])


def _has_permission_check(route: APIRoute) -> bool:
    deps = list(route.dependant.dependencies)
    while deps:
        dep = deps.pop()
        if getattr(dep.call, "permission", None):
            return True
        deps.extend(dep.dependencies)
    return False


def test_every_admin_route_checks_a_permission():
    missing = [
        f"{method} {route.path}"
        for route in app.routes
        if isinstance(route, APIRoute) and route.path.startswith("/admin")
        for method in route.methods
        if not _has_permission_check(route)
    ]
    assert missing == []


@pytest.fixture
def client_as():
    def make(user: UserOut) -> TestClient:
        app.dependency_overrides[get_neo4j_session] = lambda: object()
        app.dependency_overrides[current_user] = lambda: user
        return TestClient(app)

    yield make
    app.dependency_overrides.clear()


def test_video_permissions(client_as, monkeypatch):
    async def create_pending(*_a, **_k):
        return None

    async def link(*_a, **_k):
        return "http://api.test/files/x"

    monkeypatch.setattr(videos.repo, "create_pending", create_pending)
    monkeypatch.setattr(videos.guide_videos, "upload_link", link)
    new = {"title": "Breaking bad news", "duration_s": 5, "width": 960, "height": 540, "size_bytes": 10,
           "content_type": "video/mp4", "poster_type": "image/jpeg", "consent": True}
    adder = client_as(account(role="tutor", permissions=["videos.add"]))
    assert adder.post("/admin/videos", json=new).status_code == 201
    assert adder.delete("/admin/videos/v1").status_code == 403  # no Remove videos
    assert adder.get("/admin/users").status_code == 403
    assert adder.get("/admin/activity").status_code == 403
    student = client_as(account())
    assert student.post("/admin/videos", json=new).status_code == 403
    assert student.get("/admin/cases").status_code == 403
