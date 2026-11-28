"""Sign-in check: which tokens and accounts get through (tokens signed locally)."""
import contextlib
import time

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app import auth
from app.config import get_settings
from app.schemas.user import UserOut

ISSUER = "https://tenant.ciamlogin.com/tenant/v2.0"
AUDIENCE = get_settings().auth_api_client_id or "api-client-id"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


def token(key=KEY, **overrides) -> str:
    now = int(time.time())
    claims = {"iss": ISSUER, "aud": AUDIENCE, "oid": "user-1", "scp": "access_as_user",
              "iat": now, "nbf": now, "exp": now + 3600, **overrides}
    claims = {k: v for k, v in claims.items() if v is not None}
    return jwt.encode(claims, key, algorithm="RS256", headers={"kid": "test-kid"})


USERS = {
    "user-1": UserOut(id="user-1", email="a@x.com", name="Anna", role="user", status="active"),
    "admin-1": UserOut(id="admin-1", email="b@x.com", name="Ben", role="admin", status="active"),
    "invited-1": UserOut(id="invited-1", email="c@x.com", name="Cem", role="user", status="invited"),
    "off-1": UserOut(id="off-1", email="d@x.com", name="Dora", role="user", status="disabled"),
}


@pytest.fixture
def client(monkeypatch):
    async def key(kid):
        return jwt.PyJWK.from_dict({**jwt.algorithms.RSAAlgorithm.to_jwk(KEY.public_key(), as_dict=True), "kid": kid}) if kid == "test-kid" else None

    async def issuer():
        return ISSUER

    async def get(_session, user_id):
        return USERS.get(user_id)

    async def mark_signed_in(_session, user_id):
        u = USERS[user_id]
        return u.model_copy(update={"status": "active"}) if u.status == "invited" else u

    monkeypatch.setattr(auth.tenant_keys, "key", key)
    monkeypatch.setattr(auth.tenant_keys, "issuer", issuer)
    monkeypatch.setattr(auth.user_repo, "get", get)
    monkeypatch.setattr(auth.user_repo, "mark_signed_in", mark_signed_in)
    monkeypatch.setattr(get_settings(), "auth_api_client_id", AUDIENCE)

    class NoDatabase:  # the repository functions above are replaced; no real session needed
        def session(self, _database):
            return contextlib.nullcontext()

    monkeypatch.setattr(auth, "neo4j_driver", NoDatabase())

    app = FastAPI()

    @app.get("/me")
    async def me(user: UserOut = Depends(auth.current_user)):
        return {"id": user.id, "status": user.status}

    @app.get("/admin")
    async def admin(user: UserOut = Depends(auth.require("accounts.manage"))):
        return {"id": user.id}

    return TestClient(app)


def call(client, path="/me", tok=None):
    headers = {"Authorization": f"Bearer {tok}"} if tok else {}
    return client.get(path, headers=headers)


def test_valid_token(client):
    r = call(client, tok=token())
    assert r.status_code == 200 and r.json() == {"id": "user-1", "status": "active"}


@pytest.mark.parametrize(
    "tok",
    [
        None,  # no token
        "not-a-jwt",
        token(exp=int(time.time()) - 3600),  # expired
        token(aud="another-app"),
        token(iss="https://evil.example/v2.0"),
        token(scp="something_else"),
        token(scp=None),
        token(key=OTHER_KEY),  # signed by someone else
    ],
    ids=["missing", "garbage", "expired", "wrong-audience", "wrong-issuer", "wrong-scope", "no-scope", "bad-signature"],
)
def test_rejected_tokens(client, tok):
    assert call(client, tok=tok).status_code == 401


def test_unknown_account_is_forbidden(client):
    assert call(client, tok=token(oid="stranger")).status_code == 403


def test_disabled_account_is_forbidden(client):
    assert call(client, tok=token(oid="off-1")).status_code == 403


def test_invited_account_becomes_active(client):
    assert call(client, tok=token(oid="invited-1")).json()["status"] == "active"


def test_admin_route(client):
    assert call(client, "/admin", token(oid="admin-1")).status_code == 200
    assert call(client, "/admin", token()).status_code == 403
