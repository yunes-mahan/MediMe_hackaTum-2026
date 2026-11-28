"""Add a patient: model output -> validated draft (never published), file and web paths."""
import asyncio
import json
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.auth import current_user
from app.config import get_settings
from app.graph.driver import get_neo4j_session
from app.graph.seed.cases_loader import load_cases, load_specialties, load_tasks
from app.main import app
from app.routers import case_drafts as router
from app.schemas.user import UserOut
from app.services import case_extract

TUTOR = UserOut(id="t", email="t@x.com", name="T", role="tutor", status="active")


def model_answer() -> dict:
    """What the model returns: a seed case without id/seed_version, with small slips to clean."""
    seed = next(c for c in load_cases() if c.id == "berger-brustenge").model_dump(exclude={"id", "seed_version", "language"})
    seed["simulation"]["speed"] = 3.0  # out of range
    seed["languages"] = [{"code": "en", "proficiency": "fluent"}]  # case language missing
    seed["checklist_extra"][0]["id"] = "Asks About Rest Pain!"
    seed["tasks"] = ["history-taking", "history-taking"]
    return seed


class FakeClient:
    def __init__(self):
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))
        self.responses = SimpleNamespace(create=self.research)
        self.request = None

    def with_options(self, **_):
        return self

    async def create(self, **kwargs):
        self.request = kwargs
        message = SimpleNamespace(content=json.dumps(model_answer(), ensure_ascii=False))
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])

    async def research(self, **kwargs):
        self.research_request = kwargs
        annotation = SimpleNamespace(url="https://example.org/case")
        part = SimpleNamespace(annotations=[annotation])
        return SimpleNamespace(output=[SimpleNamespace(type="message", content=[part])], output_text="A published case ...")


def test_schema_is_strict_and_cleaning_makes_a_valid_seed():
    schema = case_extract.response_schema(["innere-medizin"], ["history-taking"])

    def check(node):
        if node.get("type") == "object":
            assert node["additionalProperties"] is False and set(node["required"]) == set(node["properties"])
            for child in node["properties"].values():
                check(child)
        if node.get("type") == "array":
            check(node["items"])

    check(schema)
    case = asyncio.run(case_extract.extract_case(
        FakeClient(), "Notizen zu einem Patienten mit Brustschmerz " * 3, language="de",
        specialties=[s.key for s in load_specialties()], tasks=[t.key for t in load_tasks()],
    ))
    assert case.simulation.speed == 1.5 and case.tasks == ["history-taking"]
    assert {"de", "en"} <= {lang.code for lang in case.languages}
    assert case.checklist_extra[0].id == "asks-about-rest-pain" and case.id.startswith("klaus-berger-")


@pytest.fixture
def client(monkeypatch):
    saved = {}
    fake = FakeClient()

    async def list_specialties(_s):
        return load_specialties()

    async def list_tasks(_s):
        return load_tasks()

    async def upsert_case(_s, case, **kwargs):
        saved["case"], saved["kwargs"] = case, kwargs
        return "created"

    monkeypatch.setattr(router.repo, "list_specialties", list_specialties)
    monkeypatch.setattr(router.repo, "list_tasks", list_tasks)
    monkeypatch.setattr(router.repo, "upsert_case", upsert_case)
    monkeypatch.setattr(router, "get_openai_client", lambda: fake)
    monkeypatch.setattr(get_settings(), "openai_api_key", "sk-test-real-looking")
    app.dependency_overrides[get_neo4j_session] = lambda: None
    app.dependency_overrides[current_user] = lambda: TUTOR
    yield TestClient(app), saved, fake
    app.dependency_overrides.clear()


def test_text_becomes_an_unverified_draft(client):
    c, saved, _ = client
    r = c.post("/case-drafts/from-text", json={"text": "Patient, 58, Druck auf der Brust beim Treppensteigen. " * 2})
    assert r.status_code == 201 and r.json()["source"] == "admin"
    kw = saved["kwargs"]
    assert kw["status"] == "draft" and kw["verified"] is False and kw["created_by"] == "t"
    assert c.post("/case-drafts/from-text", json={"text": "too short"}).status_code == 422


def test_file_and_web(client):
    c, saved, fake = client
    r = c.post("/case-drafts/from-file", files={"file": ("notes.txt", b"Patient mit Kopfschmerz seit gestern. " * 5)},
               data={"language": "de"})
    assert r.status_code == 201
    assert c.post("/case-drafts/from-file", files={"file": ("x.exe", b"MZ")}).status_code == 422
    r = c.post("/case-drafts/from-web", json={"topic": "Subarachnoidalblutung", "language": "en"})
    assert r.status_code == 201 and r.json()["source_urls"] == ["https://example.org/case"]
    assert saved["kwargs"]["source"] == "web" and saved["kwargs"]["source_urls"] == ["https://example.org/case"]
    assert fake.research_request["tools"] == [{"type": "web_search"}]


def test_without_key_a_clear_message(client, monkeypatch):
    c, _, _ = client
    monkeypatch.setattr(get_settings(), "openai_api_key", "sk-PLACEHOLDER")
    r = c.post("/case-drafts/from-text", json={"text": "x" * 50})
    assert r.status_code == 503 and "OpenAI API key" in r.json()["detail"]
