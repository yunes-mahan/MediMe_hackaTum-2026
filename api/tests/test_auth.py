"""Local sign-in: registration, login, cookie sessions, throttling."""
import pytest
from fastapi.testclient import TestClient

from app import auth
from app.main import app
from app.routers import auth as auth_router
from app.schemas.user import UserOut
from app.services import passwords


class NoSession:
    async def __aenter__(self):
        return None

    async def __aexit__(self, *_):
        return False


class FakeRepo:
    def __init__(self):
        self.users: dict[str, UserOut] = {}
        self.hashes: dict[str, str] = {}
        self.versions: dict[str, int] = {}

    async def list_all(self, _s):
        return list(self.users.values())

    async def create(self, _s, *, user_id, email, name, role, password_hash, password_must_change,
                     grants=None, invited_by=None, first_becomes_admin=False):
        if any(u.email == email for u in self.users.values()):
            return None
        if first_becomes_admin and not self.users:
            role = "admin"
        self.users[user_id] = UserOut(id=user_id, email=email, name=name, role=role, status="active")
        self.hashes[user_id], self.versions[user_id] = password_hash, 1
        return self.users[user_id]

    async def credentials(self, _s, email):
        u = next((u for u in self.users.values() if u.email == email), None)
        if u is None:
            return None
        return {"id": u.id, "status": u.status, "password_hash": self.hashes[u.id], "password_version": self.versions[u.id]}

    async def get_for_session(self, _s, user_id):
        return (self.users[user_id], self.versions[user_id]) if user_id in self.users else None

    async def mark_signed_in(self, _s, user_id):
        return self.users[user_id]


@pytest.fixture
def env(monkeypatch):
    repo = FakeRepo()
    for name in ("list_all", "create", "credentials", "get_for_session", "mark_signed_in"):
        monkeypatch.setattr(auth_router.repo, name, getattr(repo, name), raising=False)
        monkeypatch.setattr(auth.user_repo, name, getattr(repo, name), raising=False)
    monkeypatch.setattr(auth.neo4j_driver, "session", lambda _db: NoSession())
    from app.graph.driver import get_neo4j_session

    app.dependency_overrides[get_neo4j_session] = lambda: None
    monkeypatch.setattr(passwords, "login_throttle", passwords.LoginThrottle())
    yield TestClient(app), repo
    app.dependency_overrides.clear()


def register(client, email, role="student", password="long-enough-1"):
    return client.post("/auth/register", json={"name": email.split("@")[0], "email": email, "password": password, "role": role})


def test_first_account_is_admin_then_chosen_role(env):
    client, _ = env
    first = register(client, "ada@x.com", "student")
    assert first.status_code == 201 and first.json()["role"] == "admin"
    assert passwords.COOKIE_NAME in first.cookies
    assert register(TestClient(app), "tom@x.com", "tutor").json()["role"] == "tutor"
    assert register(TestClient(app), "tom@x.com").status_code == 409


def test_cookie_signs_in_and_logout_ends_it(env):
    client, _ = env
    register(client, "ada@x.com")
    assert client.get("/me").status_code == 200
    client.post("/auth/logout")
    assert client.get("/me").status_code == 401


def test_login_wrong_password_and_throttle(env):
    client, _ = env
    register(TestClient(app), "ada@x.com")
    wrong = client.post("/auth/login", json={"email": "ada@x.com", "password": "wrong"})
    assert wrong.status_code == 401 and wrong.json()["detail"] == "Email or password is wrong"
    assert passwords.COOKIE_NAME not in wrong.cookies
    ok = client.post("/auth/login", json={"email": "ADA@x.com", "password": "long-enough-1"})
    assert ok.status_code == 200 and client.get("/me").json()["email"] == "ada@x.com"
    for _ in range(5):
        client.post("/auth/login", json={"email": "ada@x.com", "password": "wrong"})
    assert client.post("/auth/login", json={"email": "ada@x.com", "password": "long-enough-1"}).status_code == 429


def test_unknown_email_looks_like_wrong_password(env):
    client, _ = env
    r = client.post("/auth/login", json={"email": "nobody@x.com", "password": "whatever"})
    assert r.status_code == 401 and r.json()["detail"] == "Email or password is wrong"


def test_old_password_version_ends_the_session(env):
    client, repo = env
    user_id = register(client, "ada@x.com").json()["id"]
    repo.versions[user_id] = 2  # password changed elsewhere
    assert client.get("/me").status_code == 401


def test_disabled_account_is_refused(env):
    client, repo = env
    user_id = register(client, "ada@x.com").json()["id"]
    repo.users[user_id] = repo.users[user_id].model_copy(update={"status": "disabled"})
    assert client.get("/me").status_code == 403
    assert client.post("/auth/login", json={"email": "ada@x.com", "password": "long-enough-1"}).status_code == 403


def test_forged_or_expired_token_is_refused(env):
    client, _ = env
    user_id = register(client, "ada@x.com").json()["id"]
    expired = passwords.session_token(user_id, 1, now=1_000_000)
    assert TestClient(app, cookies={passwords.COOKIE_NAME: expired}).get("/me").status_code == 401
    forged = passwords.session_token(user_id, 1)[:-2] + "xx"
    assert TestClient(app, cookies={passwords.COOKIE_NAME: forged}).get("/me").status_code == 401


def test_short_password_and_self_admin_refused(env):
    client, _ = env
    assert register(client, "a@x.com", password="short").status_code == 422
    assert register(client, "a@x.com", role="admin").status_code == 422


def test_registration_closed(env, monkeypatch):
    from app.config import get_settings

    client, _ = env
    register(TestClient(app), "ada@x.com")
    monkeypatch.setattr(get_settings(), "registration_open", False)
    assert register(client, "tom@x.com").status_code == 403


def test_password_hash_format():
    stored = passwords.hash_password("secret-password")
    assert stored.startswith("scrypt$") and "secret-password" not in stored
    assert passwords.verify_password("secret-password", stored)
    assert not passwords.verify_password("other", stored)
    assert not passwords.verify_password("x", "garbage")
