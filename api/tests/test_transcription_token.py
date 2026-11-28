"""Transcription-only token: with a role (Practice) or without (notes spoken from memory)."""
from fastapi.testclient import TestClient

from app.auth import current_user
from app.graph.driver import get_neo4j_session
from app.main import app
from app.routers import realtime
from app.schemas.user import UserOut
from app.services.system_prompt import NOTES_TRANSCRIPTION_PROMPT


def call(monkeypatch, body, context=None):
    sent = {}

    async def mint(_settings, payload):
        sent.update(payload)
        return "secret", 1_900_000_000

    async def fetch_role_context(_s, role_id, project_id):
        return context

    monkeypatch.setattr(realtime, "_mint_client_secret", mint)
    monkeypatch.setattr(realtime.role_repo, "fetch_role_context", fetch_role_context)
    app.dependency_overrides[get_neo4j_session] = lambda: None
    app.dependency_overrides[current_user] = lambda: UserOut(id="u", email="u@x.com", name="U", role="user", status="active")
    try:
        r = TestClient(app).post("/practice/transcription-token", json=body)
    finally:
        app.dependency_overrides.clear()
    prompt = sent.get("session", {}).get("audio", {}).get("input", {}).get("transcription", {}).get("prompt")
    return r, prompt


def test_without_role_uses_the_notes_prompt(monkeypatch):
    r, prompt = call(monkeypatch, {})
    assert r.status_code == 200 and prompt == NOTES_TRANSCRIPTION_PROMPT


def test_with_role_uses_its_vocabulary(monkeypatch):
    context = {"company_name": "Volkswagen", "role_title": "AWS", "project_name": None, "project_tech_stack": []}
    r, prompt = call(monkeypatch, {"role_id": "volkswagen-aws"}, context)
    assert r.status_code == 200 and "Volkswagen" in prompt and "AWS" in prompt


def test_unknown_role_is_404(monkeypatch):
    r, _ = call(monkeypatch, {"role_id": "nope"}, None)
    assert r.status_code == 404
