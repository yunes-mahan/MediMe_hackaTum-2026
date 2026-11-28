"""Shared test setup. Tests cover pure logic only: no database, no OpenAI calls."""
import os
import tempfile

# Environment variables win over api/.env, so tests never depend on a developer's
# local settings. Tests never connect to the database or OpenAI.
os.environ["NEO4J_PASSWORD"] = "test-only-not-a-secret"
os.environ["OPENAI_API_KEY"] = "sk-PLACEHOLDER"
os.environ["FILE_LINK_SECRET"] = "test-only-file-link-secret-0123456789"
os.environ["FILES_DIR"] = tempfile.mkdtemp(prefix="patient-prep-files-")
os.environ["API_PUBLIC_URL"] = "http://api.test"
os.environ["APP_ENV"] = "development"
os.environ["AUTH_SECRET"] = "test-only-auth-secret-0123456789abcdef"
# Same allowed origin everywhere, so CORS behaviour can be tested.
os.environ["CORS_ORIGINS"] = "http://localhost:3000"

import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def no_database_for_admin_checks(monkeypatch):
    """Router tests run without a database: activity entries are collected here instead of written."""
    from app.graph.repositories import activity

    entries: list[dict] = []

    async def record(_session, **entry):
        entries.append(entry)

    monkeypatch.setattr(activity, "record", record)
    return entries
