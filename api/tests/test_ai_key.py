"""OpenAI key set in Manage: encrypted at rest, wins over .env, never returned in full."""
import pytest
from fastapi.testclient import TestClient

from app.auth import current_user
from app.config import get_settings
from app.graph.driver import get_neo4j_session
from app.main import app
from app.routers import ai_key_admin as router
from app.schemas.user import UserOut
from app.services import ai_key

KEY = "sk-test-0123456789abcdefghijklmnopqrstuvWXYZ"
ADMIN = UserOut(id="a", email="a@x.com", name="Ada", role="admin", status="active")


@pytest.fixture(autouse=True)
def clean(tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "files_dir", str(tmp_path))
    monkeypatch.setattr(get_settings(), "openai_api_key", "sk-PLACEHOLDER")
    ai_key.remove()
    yield
    ai_key.remove()


def test_stored_encrypted_and_wins_over_env(tmp_path, monkeypatch):
    assert ai_key.missing() and ai_key.status().source is None
    monkeypatch.setattr(get_settings(), "openai_api_key", "sk-env-key-0000000000000000000000")
    assert ai_key.current_key().startswith("sk-env") and ai_key.status().source == "env"
    ai_key.save(KEY, set_by="Ada")
    assert ai_key.current_key() == KEY and ai_key.status().source == "manage"
    assert ai_key.status().hint == "sk-…WXYZ" and ai_key.status().set_by == "Ada"
    stored = (tmp_path / ".secrets" / "openai-key.json").read_text()
    assert KEY not in stored and "WXYZ" not in stored  # encrypted at rest
    assert oct((tmp_path / ".secrets" / "openai-key.json").stat().st_mode & 0o777) == "0o600"
    assert ai_key.remove() and ai_key.current_key().startswith("sk-env")


def test_a_different_auth_secret_cannot_read_it(monkeypatch):
    ai_key.save(KEY, set_by="Ada")
    monkeypatch.setattr(get_settings(), "auth_secret", "another-secret-0123456789abcdefghij")
    ai_key._changed()
    assert ai_key.current_key() is None


@pytest.mark.parametrize("bad", ["hello", "sk-short", "sk-has space in it 0123456789"])
def test_format_is_checked(bad):
    with pytest.raises(ai_key.KeyRejected):
        ai_key.check_format(bad)


@pytest.fixture
def client():
    app.dependency_overrides[get_neo4j_session] = lambda: None
    app.dependency_overrides[current_user] = lambda: ADMIN
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_route_saves_only_accepted_keys_and_never_returns_them(client, monkeypatch, no_database_for_admin_checks):
    async def accept(key):
        if key != KEY:
            raise ai_key.KeyRejected("OpenAI did not accept this key.")

    monkeypatch.setattr(router.ai_key, "verify", accept)
    r = client.put("/admin/ai-key", json={"api_key": "sk-wrong-0123456789abcdefghij"})
    assert r.status_code == 422 and "did not accept" in r.json()["detail"] and ai_key.missing()
    r = client.put("/admin/ai-key", json={"api_key": f"  {KEY}  "})
    assert r.status_code == 200 and r.json()["source"] == "manage" and KEY not in r.text
    assert KEY not in client.get("/admin/ai-key").text
    [entry] = no_database_for_admin_checks
    assert KEY not in str(entry) and entry["action"] == "settings.ai_key"
    assert client.post("/admin/ai-key/test").json()["ok"] is True
    assert client.delete("/admin/ai-key").json()["source"] is None


def test_needs_maintenance(client):
    app.dependency_overrides[current_user] = lambda: UserOut(
        id="t", email="t@x.com", name="T", role="tutor", status="active", permissions=["videos.add"]
    )
    assert client.get("/admin/ai-key").status_code == 403
    assert client.put("/admin/ai-key", json={"api_key": KEY}).status_code == 403
