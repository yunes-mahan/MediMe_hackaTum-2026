"""Admin account management: who may do what, and how failures are reported."""
import pytest
from fastapi.testclient import TestClient

from app.auth import current_user
from app.graph.driver import get_neo4j_session
from app.main import app
from app.routers import accounts
from app.schemas.user import UserOut
from app.services.accounts_graph import AccountExists, TenantAccount

ADMIN = UserOut(id="admin-1", email="admin@x.com", name="Ada", role="admin", status="active")
USER = UserOut(id="user-1", email="anna@x.com", name="Anna", role="user", status="active")


class FakeRepo:
    def __init__(self):
        self.users = {u.id: u for u in (ADMIN, USER)}

    async def get(self, _s, user_id):
        return self.users.get(user_id)

    async def get_by_email(self, _s, email):
        return next((u for u in self.users.values() if u.email == email.lower()), None)

    async def create(self, _s, *, user_id, email, name, grants, invited_by):
        self.users[user_id] = UserOut(id=user_id, email=email, name=name, role="user", status="invited",
                                      invited_by=invited_by, permissions=grants.permissions,
                                      company_permissions=grants.company_permissions)
        return self.users[user_id]

    async def list_all(self, _s):
        return list(self.users.values())

    async def set_permissions(self, _s, user_id, grants):
        self.users[user_id] = self.users[user_id].model_copy(
            update={"permissions": grants.permissions, "company_permissions": grants.company_permissions}
        )
        return self.users[user_id]

    async def unknown_companies(self, _s, names):
        return [n for n in names if n != "Volkswagen"]

    async def set_status(self, _s, user_id, status):
        self.users[user_id] = self.users[user_id].model_copy(update={"status": status})
        return self.users[user_id]

    async def mark_removed(self, _s, user_id):
        self.users[user_id] = self.users[user_id].model_copy(update={"status": "removed", "email": None, "name": None})


@pytest.fixture
def env(monkeypatch):
    repo, graph_calls, mails = FakeRepo(), [], []

    async def create_account(email, name):
        if email == "taken@x.com":
            raise AccountExists("exists")
        if email == "racing@x.com":
            raise AccountExists("exists")
        graph_calls.append(("create", email))
        return TenantAccount(id=f"new-{email}", email=email, name=name, enabled=True)

    async def find_by_email(email):
        return TenantAccount(id="tenant-taken", email=email, name="T", enabled=True) if email == "taken@x.com" else None

    async def set_enabled(account_id, enabled):
        graph_calls.append(("enabled", account_id, enabled))

    async def delete_account(account_id):
        graph_calls.append(("delete", account_id))

    async def send_invitation(email, name, invited_by=None):
        if email == "nomail@x.com":
            raise RuntimeError("mail down")
        mails.append(email)

    for name in ("get", "get_by_email", "create", "list_all", "set_permissions", "unknown_companies", "set_status", "mark_removed"):
        monkeypatch.setattr(accounts.repo, name, getattr(repo, name))
    monkeypatch.setattr(accounts.accounts_graph, "create_account", create_account)
    monkeypatch.setattr(accounts.accounts_graph, "find_by_email", find_by_email)
    monkeypatch.setattr(accounts.accounts_graph, "set_enabled", set_enabled)
    monkeypatch.setattr(accounts.accounts_graph, "delete_account", delete_account)
    monkeypatch.setattr(accounts.invitations, "send_invitation", send_invitation)

    async def delete_all_for_user(_s, user_id):
        graph_calls.append(("delete interviews", user_id))
        return [f"{user_id}/s1"]

    async def delete_recording(name):
        graph_calls.append(("delete recording", name))

    async def remove_reviewer(_s, user_id):
        graph_calls.append(("drop open feedback requests", user_id))

    monkeypatch.setattr(accounts.history_repo, "delete_all_for_user", delete_all_for_user)
    monkeypatch.setattr(accounts.peer_repo, "remove_reviewer", remove_reviewer)
    monkeypatch.setattr(accounts.recordings, "delete_recording", delete_recording)
    app.dependency_overrides[get_neo4j_session] = lambda: None
    who = {"user": ADMIN}
    app.dependency_overrides[current_user] = lambda: who["user"]
    yield TestClient(app), repo, graph_calls, mails, who
    app.dependency_overrides.clear()


def test_normal_user_cannot_manage_accounts(env):
    client, _, _, _, who = env
    who["user"] = USER
    assert client.get("/admin/users").status_code == 403
    assert client.post("/admin/users", json={"name": "B", "email": "b@x.com"}).status_code == 403
    assert client.get("/me").json()["id"] == "user-1"  # but /me works


def test_add_account_creates_saves_and_invites(env):
    client, repo, graph_calls, mails, _ = env
    r = client.post("/admin/users", json={"name": "Ben", "email": "Ben@X.com", "role": "user"})
    assert r.status_code == 201 and r.json()["email_sent"] is True and "spam" in r.json()["message"]
    assert graph_calls == [("create", "ben@x.com")] and mails == ["ben@x.com"]
    assert repo.users["new-ben@x.com"].status == "invited"


def test_add_existing_app_account_is_refused(env):
    client, _, graph_calls, _, _ = env
    assert client.post("/admin/users", json={"name": "A", "email": "anna@x.com"}).status_code == 409
    assert graph_calls == []


def test_sign_in_account_without_app_account_is_linked(env):
    client, repo, _, mails, _ = env
    r = client.post("/admin/users", json={"name": "T", "email": "taken@x.com"})
    assert r.status_code == 201 and repo.users["tenant-taken"].email == "taken@x.com"
    assert mails == ["taken@x.com"]
    # Exists but not searchable yet (replication delay): clear message, nothing saved.
    assert client.post("/admin/users", json={"name": "R", "email": "racing@x.com"}).status_code == 409


def test_failed_email_keeps_the_account(env):
    client, repo, _, _, _ = env
    r = client.post("/admin/users", json={"name": "N", "email": "nomail@x.com"})
    assert r.status_code == 201 and r.json()["email_sent"] is False and "Resend" in r.json()["message"]
    assert repo.users["new-nomail@x.com"].status == "invited"


def test_admin_cannot_lock_themselves_out(env):
    client, _, graph_calls, _, _ = env
    assert client.post("/admin/users/admin-1/disable").status_code == 400
    assert client.delete("/admin/users/admin-1").status_code == 400
    r = client.put("/admin/users/admin-1/permissions", json={"permissions": ["maintenance"]})
    assert r.status_code == 400 and "yourself" in r.json()["detail"]
    assert graph_calls == []


def test_disable_enable_remove(env):
    client, repo, graph_calls, _, _ = env
    assert client.post("/admin/users/user-1/disable").json()["status"] == "disabled"
    assert client.post("/admin/users/user-1/enable").json()["status"] == "invited"  # never signed in
    assert client.delete("/admin/users/user-1").status_code == 204
    assert repo.users["user-1"].status == "removed" and repo.users["user-1"].email is None
    assert graph_calls == [
        ("enabled", "user-1", False),
        ("enabled", "user-1", True),
        ("delete interviews", "user-1"),  # interviews and recordings go with the account
        ("delete recording", "user-1/s1"),
        ("drop open feedback requests", "user-1"),  # as a colleague; given feedback stays
        ("delete", "user-1"),
    ]
    assert client.post("/admin/users/user-1/disable").status_code == 404  # removed is gone


def test_resend_only_for_invited(env):
    client, _, _, mails, _ = env
    assert client.post("/admin/users/user-1/resend").status_code == 400  # active
    client.post("/admin/users", json={"name": "Ben", "email": "ben@x.com"})
    assert client.post("/admin/users/new-ben@x.com/resend").status_code == 200
    assert mails == ["ben@x.com", "ben@x.com"]


def test_account_service_not_set_up_gives_clear_503(env, monkeypatch, caplog):
    client, repo, _, mails, _ = env
    reason = "Key Vault https://kv/ has no certificate 'graph-api-cert'"

    async def not_configured(*_args):
        raise accounts.accounts_graph.GraphNotConfigured(reason)

    monkeypatch.setattr(accounts.accounts_graph, "create_account", not_configured)
    monkeypatch.setattr(accounts.accounts_graph, "set_enabled", not_configured)
    message = {"detail": "Invitations are not set up correctly. Ask an admin."}
    with caplog.at_level("ERROR"):
        r = client.post("/admin/users", json={"name": "Ben", "email": "ben@x.com"})
        assert (r.status_code, r.json()) == (503, message)
        assert "new-ben@x.com" not in repo.users and mails == []  # nothing half-created
        r = client.post("/admin/users/user-1/disable")
        assert (r.status_code, r.json()) == (503, message)
    assert reason in caplog.text  # the developer sees why



def test_permissions_with_company_scope(env, no_database_for_admin_checks):
    client, repo, _, _, _ = env
    body = {"permissions": ["videos.add"], "company_permissions": {"Volkswagen": ["knowledge.edit", "videos.add"]}}
    user = client.put("/admin/users/user-1/permissions", json=body).json()
    # Already granted for all companies: not repeated per company.
    assert user["permissions"] == ["videos.add"] and user["company_permissions"] == {"Volkswagen": ["knowledge.edit"]}
    [entry] = no_database_for_admin_checks
    assert entry["action"] == "account.permissions" and entry["changes"]["after"]["permissions"] == ["videos.add"]
    # Only video and knowledge permissions can be given per company.
    bad = {"company_permissions": {"Volkswagen": ["accounts.manage"]}}
    assert client.put("/admin/users/user-1/permissions", json=bad).status_code == 422


def test_unknown_company_is_refused_before_anything_is_created(env):
    client, _, graph_calls, mails, _ = env
    body = {"name": "Ben", "email": "ben@x.com", "company_permissions": {"Nowhere": ["videos.add"]}}
    r = client.post("/admin/users", json=body)
    assert r.status_code == 400 and "Nowhere" in r.json()["detail"]
    assert graph_calls == [] and mails == []


def test_last_account_manager_is_kept(env):
    client, repo, _, _, who = env
    # Two managers: one may lose it. Then the other is the last and keeps it.
    client.put("/admin/users/user-1/permissions", json={"permissions": ["accounts.manage"]})
    assert client.put("/admin/users/user-1/permissions", json={"permissions": []}).status_code == 200
    who["user"] = repo.users["user-1"].model_copy(update={"permissions": ["accounts.manage"]})
    r = client.put("/admin/users/admin-1/permissions", json={"permissions": []})
    assert r.status_code == 400 and "At least one account" in r.json()["detail"]


def test_scoped_editor_cannot_manage_accounts(env):
    client, _, _, _, who = env
    who["user"] = USER.model_copy(update={"company_permissions": {"Volkswagen": ["knowledge.edit"]}})
    assert client.get("/admin/users").status_code == 403
