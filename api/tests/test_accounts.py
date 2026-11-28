"""Admin account management: who may do what, one-time passwords, roles, last admin."""
import pytest
from fastapi.testclient import TestClient

from app.auth import current_user
from app.graph.driver import get_neo4j_session
from app.main import app
from app.routers import accounts
from app.schemas.user import ALL_PERMISSIONS, UserOut
from app.services import passwords

ADMIN = UserOut(id="admin-1", email="admin@x.com", name="Ada", role="admin", status="active")
USER = UserOut(id="user-1", email="anna@x.com", name="Anna", role="student", status="active")


class FakeRepo:
    def __init__(self):
        self.users = {u.id: u for u in (ADMIN, USER)}
        self.hashes: dict[str, str] = {}

    async def get(self, _s, user_id):
        return self.users.get(user_id)

    async def create(self, _s, *, user_id, email, name, role, password_hash, password_must_change,
                     grants=None, invited_by=None, first_becomes_admin=False):
        if any(u.email == email for u in self.users.values()):
            return None
        self.users[user_id] = UserOut(
            id=user_id, email=email, name=name, role=role, status="active", invited_by=invited_by,
            password_must_change=password_must_change,
            permissions=grants.permissions if grants else [],
        )
        self.hashes[user_id] = password_hash
        return self.users[user_id]

    async def list_all(self, _s):
        return [u for u in self.users.values() if u.status != "removed"]

    async def set_permissions(self, _s, user_id, grants):
        self.users[user_id] = UserOut(**{
            **self.users[user_id].model_dump(),
            "permissions": grants.permissions,
        })
        return self.users[user_id]

    async def set_status(self, _s, user_id, status):
        self.users[user_id] = self.users[user_id].model_copy(update={"status": status})
        return self.users[user_id]

    async def set_role(self, _s, user_id, role):
        data = self.users[user_id].model_dump()
        self.users[user_id] = UserOut(**{**data, "role": role, "permissions": [] if role != "admin" else data["permissions"]})
        return self.users[user_id]

    async def set_password(self, _s, user_id, password_hash, *, must_change):
        self.hashes[user_id] = password_hash
        self.users[user_id] = self.users[user_id].model_copy(update={"password_must_change": must_change})
        return 2

    async def password_hash_of(self, _s, user_id):
        return self.hashes.get(user_id)

    async def mark_removed(self, _s, user_id):
        self.users[user_id] = self.users[user_id].model_copy(update={"status": "removed", "email": None, "name": None})


@pytest.fixture
def env(monkeypatch):
    repo, calls = FakeRepo(), []
    for name in ("get", "create", "list_all", "set_permissions", "set_status", "set_role",
                 "set_password", "password_hash_of", "mark_removed"):
        monkeypatch.setattr(accounts.repo, name, getattr(repo, name))

    async def delete_all_for_user(_s, user_id):
        calls.append(("delete sessions", user_id))
        return [f"{user_id}/s1"]

    async def remove_reviewer(_s, user_id):
        calls.append(("drop open feedback requests", user_id))

    monkeypatch.setattr(accounts.patient_session_repo, "delete_all_for_user", delete_all_for_user)
    monkeypatch.setattr(accounts.notifications_repo, "remove_reviewer", remove_reviewer)

    async def delete_recording(name):
        calls.append(("delete recording", name))

    monkeypatch.setattr(accounts.recordings, "delete", delete_recording)

    async def drop_attempts(_s, user_id):
        calls.append(("delete practice answers", user_id))

    monkeypatch.setattr(accounts.practice_attempt_repo, "delete_all_for_user", drop_attempts)
    app.dependency_overrides[get_neo4j_session] = lambda: None
    who = {"user": ADMIN}
    app.dependency_overrides[current_user] = lambda: who["user"]
    yield TestClient(app), repo, calls, who
    app.dependency_overrides.clear()


def test_admin_role_has_every_permission():
    assert set(ADMIN.permissions) == set(ALL_PERMISSIONS) and USER.permissions == []
    # Accounts of the interview app: "user" reads as student.
    assert UserOut(id="x", email=None, name=None, role="user", status="active").role == "student"


def test_student_cannot_manage_accounts(env):
    client, _, _, who = env
    who["user"] = USER
    assert client.get("/admin/users").status_code == 403
    assert client.post("/admin/users", json={"name": "B", "email": "b@x.com"}).status_code == 403
    assert client.get("/me").json()["id"] == "user-1"  # but /me works


def test_add_account_returns_a_one_time_password_once(env):
    client, repo, _, _ = env
    r = client.post("/admin/users", json={"name": "Ben", "email": "Ben@X.com", "role": "tutor"})
    assert r.status_code == 201
    body = r.json()
    user_id, password = body["user"]["id"], body["password"]
    assert len(password) == 12 and body["user"]["role"] == "tutor" and body["user"]["password_must_change"]
    assert repo.users[user_id].email == "ben@x.com"
    assert passwords.verify_password(password, repo.hashes[user_id]) and password not in repo.hashes[user_id]
    assert client.post("/admin/users", json={"name": "B", "email": "ben@x.com"}).status_code == 409


def test_new_one_time_password(env):
    client, repo, _, _ = env
    r = client.post("/admin/users/user-1/password")
    assert r.status_code == 200 and passwords.verify_password(r.json()["password"], repo.hashes["user-1"])
    assert repo.users["user-1"].password_must_change
    assert client.post("/admin/users/admin-1/password").status_code == 400  # not your own


def test_change_own_password(env):
    client, repo, _, who = env
    who["user"] = USER
    repo.hashes["user-1"] = passwords.hash_password("old-password-1")
    wrong = client.post("/me/password", json={"current_password": "nope", "new_password": "new-password-1"})
    assert wrong.status_code == 400
    ok = client.post("/me/password", json={"current_password": "old-password-1", "new_password": "new-password-1"})
    assert ok.status_code == 204 and passwords.COOKIE_NAME in ok.cookies
    assert passwords.verify_password("new-password-1", repo.hashes["user-1"])


def test_roles_and_last_admin(env):
    client, _, _, _ = env
    assert client.put("/admin/users/user-1/role", json={"role": "tutor"}).json()["role"] == "tutor"
    r = client.put("/admin/users/admin-1/role", json={"role": "student"})
    assert r.status_code == 400 and "admin" in r.json()["detail"]
    # With a second admin, the first may step down.
    client.put("/admin/users/user-1/role", json={"role": "admin"})
    assert client.put("/admin/users/admin-1/role", json={"role": "student"}).json()["role"] == "student"


def test_admin_cannot_lock_themselves_out(env):
    client, _, calls, _ = env
    assert client.post("/admin/users/admin-1/disable").status_code == 400
    assert client.delete("/admin/users/admin-1").status_code == 400
    assert calls == []


def test_disable_enable_remove(env):
    client, repo, calls, _ = env
    assert client.post("/admin/users/user-1/disable").json()["status"] == "disabled"
    assert client.post("/admin/users/user-1/enable").json()["status"] == "active"
    assert client.delete("/admin/users/user-1").status_code == 204
    assert repo.users["user-1"].status == "removed" and repo.users["user-1"].email is None
    assert calls == [
        ("delete sessions", "user-1"),  # conversations go with the account
        ("delete recording", "user-1/s1"),
        ("delete practice answers", "user-1"),
        ("drop open feedback requests", "user-1"),
    ]


def test_permissions(env, no_database_for_admin_checks):
    client, _, _, _ = env
    user = client.put("/admin/users/user-1/permissions", json={"permissions": ["videos.add", "videos.add"]}).json()
    assert user["permissions"] == ["videos.add"]
    [entry] = no_database_for_admin_checks
    assert entry["action"] == "account.permissions" and entry["changes"]["after"]["permissions"] == ["videos.add"]
    assert client.put("/admin/users/user-1/permissions", json={"permissions": ["knowledge.everything"]}).status_code == 422


def test_editor_cannot_manage_accounts(env):
    client, _, _, who = env
    who["user"] = USER.model_copy(update={"permissions": ["knowledge.edit"]})
    assert client.get("/admin/users").status_code == 403
