"""Transcription-only token: for a case (Practice answers) or without (describing a new patient)."""
from fastapi.testclient import TestClient

from app.auth import current_user
from app.graph.driver import get_neo4j_session
from app.main import app
from app.routers import realtime
from app.schemas.user import UserOut


def call(monkeypatch, body, chart=None):
    sent = {}

    async def mint(_settings, payload):
        sent.update(payload)
        return "secret", 1_900_000_000

    async def get_chart(_s, case_id):
        return chart

    monkeypatch.setattr(realtime, "mint_client_secret", mint)
    monkeypatch.setattr(realtime.patient_case_repo, "get_chart", get_chart)
    app.dependency_overrides[get_neo4j_session] = lambda: None
    app.dependency_overrides[current_user] = lambda: UserOut(
        id="u", email="u@x.com", name="U", role="student", status="active"
    )
    try:
        r = TestClient(app).post("/practice/transcription-token", json=body)
    finally:
        app.dependency_overrides.clear()
    prompt = sent.get("session", {}).get("audio", {}).get("input", {}).get("transcription", {}).get("prompt")
    return r, prompt


def test_without_case_uses_the_notes_prompt(monkeypatch):
    r, prompt = call(monkeypatch, {})
    assert r.status_code == 200 and prompt == realtime.NOTES_PROMPT


def test_with_case_names_the_consultation(monkeypatch):
    class Chart:
        title = "Bellender Husten"

    r, prompt = call(monkeypatch, {"case_id": "demir-pseudokrupp"}, Chart())
    assert r.status_code == 200 and "Bellender Husten" in prompt


def test_unknown_case_is_404(monkeypatch):
    r, _ = call(monkeypatch, {"case_id": "nope"}, None)
    assert r.status_code == 404
