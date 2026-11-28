"""Graph sign-in with the Key Vault certificate: assertion format, version choice, clear errors."""
import asyncio
import hashlib
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from azure.core.credentials import AccessToken
from azure.core.exceptions import ClientAuthenticationError, HttpResponseError, ResourceNotFoundError
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa, utils

from app.services import accounts_graph, graph_signin
from app.services.graph_signin import GraphSignIn, SignInNotConfigured, build_assertion

CLIENT = "api-client-id"
TENANT = "tenant-id"
TOKEN_URL = f"https://login.microsoftonline.com/{TENANT}/oauth2/v2.0/token"
NOW = datetime.now(UTC)
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


def local_sign(digest: bytes) -> bytes:
    """What Key Vault does: RS256 over an already computed SHA-256 digest."""
    return KEY.sign(digest, padding.PKCS1v15(), utils.Prehashed(hashes.SHA256()))


# --- the assertion -----------------------------------------------------------


def test_assertion_verifies_with_the_public_key_and_has_exact_claims():
    cert_hash = hashlib.sha256(b"certificate").digest()
    token = build_assertion(CLIENT, TOKEN_URL, cert_hash, local_sign, now=1_000_000)
    claims = jwt.decode(
        token, KEY.public_key(), algorithms=["RS256"], audience=TOKEN_URL, options={"verify_exp": False, "verify_nbf": False}
    )
    assert set(claims) == {"iss", "sub", "aud", "jti", "nbf", "exp"}
    assert claims["iss"] == claims["sub"] == CLIENT
    assert (claims["nbf"], claims["exp"]) == (1_000_000, 1_000_600)
    header = jwt.get_unverified_header(token)
    assert header == {"alg": "RS256", "typ": "JWT", "x5t#S256": graph_signin._b64url(cert_hash)}


def test_every_assertion_has_a_new_id():
    a = jwt.decode(build_assertion(CLIENT, TOKEN_URL, b"x", local_sign), options={"verify_signature": False})
    b = jwt.decode(build_assertion(CLIENT, TOKEN_URL, b"x", local_sign), options={"verify_signature": False})
    assert a["jti"] != b["jti"]


# --- fakes for Key Vault and Entra ---------------------------------------------


class Props:
    def __init__(self, version, created_days_ago, expires_in_days=300, enabled=True):
        self.version = version
        self.enabled = enabled
        self.created_on = NOW - timedelta(days=created_days_ago)
        self.expires_on = NOW + timedelta(days=expires_in_days)
        self.x509_thumbprint = hashlib.sha1(version.encode()).digest()


class Cert:
    def __init__(self, version):
        self.key_id = f"https://kv/keys/graph-api-cert/{version}"
        self.cer = f"der-{version}".encode()


class FakeCertificates:
    def __init__(self, versions=(), error=None):
        self.versions, self.error = list(versions), error

    def list_properties_of_certificate_versions(self, name):
        if self.error:
            raise self.error
        return self.versions

    def get_certificate_version(self, name, version):
        return Cert(version)

    def close(self):
        pass


class SignResult:
    signature = b"sig"


class FakeCrypto:
    def __init__(self, key_id, credential):
        self.key_id = key_id

    def sign(self, algorithm, digest):
        return SignResult()


def fake_entra(known_versions, calls):
    """Accepts only assertions from keys of the uploaded versions."""

    class FakeAssertionCredential:
        def __init__(self, tenant, client, func):
            self.func = func

        def get_token(self, scope):
            assertion = self.func()
            version = next(v for v in ("v1", "v2", "v3") if graph_signin._b64url(
                hashlib.sha256(f"der-{v}".encode()).digest()) in str(jwt.get_unverified_header(assertion)))
            calls.append(version)
            if version not in known_versions:
                raise ClientAuthenticationError("AADSTS700027: Client assertion contains an invalid signature.")
            return AccessToken(f"token-{version}", 9_999_999_999)

        def close(self):
            pass

    return FakeAssertionCredential


def signin(certificates, known, calls, vault_url="https://kv/"):
    return GraphSignIn(
        vault_url,
        "graph-api-cert",
        TENANT,
        CLIENT,
        vault_credential=object(),
        certificate_client=certificates,
        assertion_credential=fake_entra(known, calls),
        crypto_client=FakeCrypto,
    )


# --- version choice ------------------------------------------------------------


def test_newest_version_is_used_when_uploaded():
    calls = []
    s = signin(FakeCertificates([Props("v1", 300), Props("v2", 10)]), {"v1", "v2"}, calls)
    assert s.get_token_sync("scope").token == "token-v2"
    status = s.status()
    assert status.in_use.version == "v2" and status.renewal_waiting is None and status.warning is None


def test_falls_back_to_previous_version_until_renewal_is_uploaded():
    calls = []
    s = signin(FakeCertificates([Props("v1", 300, expires_in_days=25), Props("v2", 5)]), {"v1"}, calls)
    assert s.get_token_sync("scope").token == "token-v1"
    assert calls == ["v2", "v1"]
    status = s.status()
    assert status.in_use.version == "v1" and status.renewal_waiting.version == "v2"
    assert "not uploaded yet" in status.warning
    # Remembered: next call goes straight to v1.
    s.get_token_sync("scope")
    assert calls == ["v2", "v1", "v1"]


def test_only_the_two_newest_unexpired_enabled_versions_are_tried():
    calls = []
    versions = [Props("v1", 700, expires_in_days=-1), Props("v2", 400), Props("v3", 10, enabled=False)]
    s = signin(FakeCertificates(versions), {"v2"}, calls)
    assert s.get_token_sync("scope").token == "token-v2"
    assert calls == ["v2"]


def test_both_versions_rejected_names_the_thumbprints():
    calls = []
    s = signin(FakeCertificates([Props("v1", 300), Props("v2", 10)]), set(), calls)
    with pytest.raises(SignInNotConfigured, match="upload the public certificate") as err:
        s.get_token_sync("scope")
    assert hashlib.sha1(b"v2").hexdigest().upper() in str(err.value)


def test_expiry_soon_without_renewal_warns():
    s = signin(FakeCertificates([Props("v1", 340, expires_in_days=20)]), {"v1"}, [])
    s.get_token_sync("scope")
    assert "expires on" in s.status().warning


# --- setup problems are "not configured", never a crash ---------------------------


@pytest.mark.parametrize(
    ("certificates", "vault_url", "message"),
    [
        (FakeCertificates([]), "https://kv/", "no enabled, unexpired version"),
        (FakeCertificates(error=ResourceNotFoundError("nope")), "https://kv/", "has no certificate 'graph-api-cert'"),
        (FakeCertificates(error=HttpResponseError("Forbidden")), "https://kv/", "Key Vault Certificate User"),
        (FakeCertificates(error=ClientAuthenticationError("no login")), "https://kv/", "az login"),
        (FakeCertificates([Props("v1", 1)]), "", "KEY_VAULT_URL is empty"),
    ],
)
def test_setup_problems_are_clear(certificates, vault_url, message):
    with pytest.raises(SignInNotConfigured, match=message):
        signin(certificates, {"v1"}, [], vault_url=vault_url).get_token_sync("scope")


def test_graph_requests_turn_setup_problems_into_graph_not_configured(monkeypatch):
    monkeypatch.setattr(graph_signin, "_signin", signin(FakeCertificates([]), set(), []))
    try:
        with pytest.raises(accounts_graph.GraphNotConfigured, match="no enabled"):
            asyncio.run(accounts_graph.find_by_email("a@x.com"))
    finally:
        graph_signin._signin = None


# --- admin status page ---------------------------------------------------------


def admin_status(monkeypatch, s, user=None):
    from fastapi.testclient import TestClient

    from app.auth import current_user
    from app.main import app
    from app.schemas.user import UserOut

    who = user or UserOut(id="a", email="a@x.com", name="A", role="admin", status="active")
    monkeypatch.setattr(graph_signin, "_signin", s)
    app.dependency_overrides[current_user] = lambda: who
    try:
        return TestClient(app).get("/admin/maintenance/graph-certificate")
    finally:
        app.dependency_overrides.clear()
        graph_signin._signin = None


def test_status_page_shows_renewal_waiting_and_rechecks_after_upload(monkeypatch):
    calls, known = [], {"v1"}
    s = signin(FakeCertificates([Props("v1", 300), Props("v2", 5)]), known, calls)
    body = admin_status(monkeypatch, s).json()
    assert body["ok"] and body["renewal_waiting"] and "not uploaded yet" in body["warning"]
    assert body["thumbprint"] == hashlib.sha1(b"v1").hexdigest().upper()
    known.add("v2")  # the admin uploads the renewed certificate
    body = admin_status(monkeypatch, s).json()
    assert body["ok"] and not body["renewal_waiting"] and body["warning"] is None
    assert body["thumbprint"] == hashlib.sha1(b"v2").hexdigest().upper()


def test_status_page_shows_why_sign_in_fails(monkeypatch):
    body = admin_status(monkeypatch, signin(FakeCertificates([]), set(), [])).json()
    assert body["ok"] is False and "no enabled, unexpired version" in body["error"]


def test_status_page_is_admin_only(monkeypatch):
    from app.schemas.user import UserOut

    user = UserOut(id="u", email="u@x.com", name="U", role="user", status="active")
    assert admin_status(monkeypatch, signin(FakeCertificates([]), set(), []), user).status_code == 403
