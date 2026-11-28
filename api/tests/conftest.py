"""Shared test setup. Tests cover pure logic only: no database, no Azure calls."""
import os

# A developer's api/.env may point at Key Vault; tests must never call it.
# Environment variables win over .env, so an empty value switches it off.
os.environ["KEY_VAULT_URL"] = ""
# The real password lives in Key Vault, not .env (and CI has no .env). Tests
# never connect to the database, so a placeholder satisfies the settings.
os.environ.setdefault("NEO4J_PASSWORD", "test-only-not-a-secret")
# Same allowed origin everywhere, so CORS behaviour can be tested.
os.environ["CORS_ORIGINS"] = "http://localhost:3000"

import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def no_database_for_admin_checks(monkeypatch):
    """Router tests run without a database: items belong to no company unless a test
    says otherwise, and activity entries are collected here instead of written."""
    from app.graph.repositories import activity, ownership

    entries: list[dict] = []

    async def company_of(_session, _kind, _key):
        return None

    async def record(_session, **entry):
        entries.append(entry)

    monkeypatch.setattr(ownership, "company_of", company_of)
    monkeypatch.setattr(activity, "record", record)
    return entries
