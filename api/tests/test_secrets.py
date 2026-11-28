"""Secrets from Key Vault: known names only, Key Vault wins, clear errors without values."""
import pytest
from azure.core.exceptions import ClientAuthenticationError, HttpResponseError, ResourceNotFoundError

from app import config

VAULT = "https://kv-test.vault.azure.net/"
VALUE = "s3cret-value-never-shown"


class FakeSecret:
    def __init__(self, value):
        self.value = value


def fake_vault(monkeypatch, secrets=None, error=None):
    asked = []

    class FakeClient:
        def __init__(self, url, credential):
            assert url == VAULT

        def get_secret(self, name):
            asked.append(name)
            if error:
                raise error
            if name not in (secrets or {}):
                raise ResourceNotFoundError("not found")
            return FakeSecret(secrets[name])

        def close(self):
            pass

    class FakeCredential:
        def close(self):
            pass

    monkeypatch.setattr(config, "SecretClient", FakeClient)
    monkeypatch.setattr(config, "DefaultAzureCredential", FakeCredential)
    return asked


def test_reads_only_known_secrets_and_optional_may_be_missing(monkeypatch):
    asked = fake_vault(monkeypatch, {"neo4j-password": VALUE})
    assert config.secrets_from_key_vault(VAULT) == {"neo4j_password": VALUE}
    assert asked == ["neo4j-password"]


def test_key_vault_wins_over_env(monkeypatch):
    fake_vault(monkeypatch, {"neo4j-password": VALUE})
    monkeypatch.setenv("KEY_VAULT_URL", VAULT)
    monkeypatch.setenv("NEO4J_PASSWORD", "from-env")
    config.get_settings.cache_clear()
    try:
        assert config.get_settings().neo4j_password == VALUE
    finally:
        config.get_settings.cache_clear()


def test_missing_required_secret_names_it(monkeypatch):
    fake_vault(monkeypatch, {"other-secret": VALUE})
    with pytest.raises(RuntimeError, match="no secret 'neo4j-password'") as err:
        config.secrets_from_key_vault(VAULT)
    assert VALUE not in str(err.value)


@pytest.mark.parametrize(
    ("error", "message"),
    [
        (ClientAuthenticationError("no credential"), "Could not sign in"),
        (HttpResponseError("Forbidden"), "refused secret 'neo4j-password'"),
    ],
)
def test_access_problems_stop_with_clear_error(monkeypatch, error, message):
    fake_vault(monkeypatch, error=error)
    with pytest.raises(RuntimeError, match=message) as err:
        config.secrets_from_key_vault(VAULT)
    assert VAULT in str(err.value)


def test_without_vault_url_no_key_vault_call(monkeypatch):
    asked = fake_vault(monkeypatch, {"neo4j-password": VALUE})
    monkeypatch.setenv("NEO4J_PASSWORD", "from-env")
    config.get_settings.cache_clear()
    try:
        assert config.get_settings().neo4j_password == "from-env"
        assert asked == []
    finally:
        config.get_settings.cache_clear()


def test_old_graph_settings_in_env_are_ignored(monkeypatch):
    """A developer's .env from before the certificate still loads."""
    monkeypatch.setenv("GRAPH_AUTH", "managed_identity")
    monkeypatch.setenv("GRAPH_CLIENT_SECRET", "old")
    config.get_settings.cache_clear()
    try:
        s = config.get_settings()
        assert s.graph_cert_name == "graph-api-cert"
        assert not hasattr(s, "graph_client_secret") and not hasattr(s, "graph_auth")
    finally:
        config.get_settings.cache_clear()
