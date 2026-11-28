"""Practice scenarios: students never see the expected points; answers are graded against them."""
import json
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.auth import current_user
from app.config import get_settings
from app.graph.driver import get_neo4j_session
from app.graph.seed.cases_loader import load_cases
from app.main import app
from app.routers import cases as router
from app.schemas.patient_case import ScenarioOut
from app.schemas.user import UserOut

STUDENT = UserOut(id="s", email="s@x.com", name="S", role="student", status="active")


def test_every_case_has_scenarios_and_students_never_see_the_points():
    assert all(len(c.scenarios) >= 2 for c in load_cases())
    assert set(ScenarioOut.model_fields) == {"id", "situation", "patient_says"}


class FakeClient:
    def __init__(self):
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))
        self.request = None

    async def create(self, **kwargs):
        self.request = kwargs
        schema = kwargs["response_format"]["json_schema"]["schema"]
        good = schema["properties"]["points_met"]["items"]["enum"]
        payload = {"rating": 4, "points_met": good[:1], "points_missed": good[1:], "pitfalls_hit": [],
                   "comment": "Gut.", "better_response": "Das klingt belastend."}
        message = SimpleNamespace(content=json.dumps(payload, ensure_ascii=False))
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])


@pytest.fixture
def client(monkeypatch):
    case = next(c for c in load_cases() if c.id == "weber-depression")
    scenario = case.scenarios[0]
    fake = FakeClient()

    async def get_chart(_s, case_id, include_drafts=False, include_after_call=False):
        return SimpleNamespace(language=case.language, title=case.title) if case_id == case.id else None

    async def get_scenario(_s, case_id, scenario_id):
        return scenario if scenario_id == scenario.id else None

    monkeypatch.setattr(router.repo, "get_chart", get_chart)
    monkeypatch.setattr(router.repo, "get_scenario", get_scenario)
    saved = []

    async def save_attempt(_s, **kw):
        saved.append(kw)
        return "a1"

    monkeypatch.setattr(router.practice_attempt, "save", save_attempt)
    fake.saved = saved
    monkeypatch.setattr(router, "get_openai_client", lambda: fake)
    monkeypatch.setattr(get_settings(), "openai_api_key", "sk-test-real-looking")
    app.dependency_overrides[get_neo4j_session] = lambda: None
    app.dependency_overrides[current_user] = lambda: STUDENT
    yield TestClient(app), fake, case, scenario
    app.dependency_overrides.clear()


def test_answer_is_graded_against_the_points(client):
    c, fake, case, scenario = client
    r = c.post(f"/cases/{case.id}/scenarios/{scenario.id}/feedback", json={"answer": "It sounds like everything feels pointless right now."})
    assert r.status_code == 200 and r.json()["rating"] == 4
    assert r.json()["points_met"] == scenario.good_points[:1]
    [kept] = fake.saved  # kept in the history, with the student's keep time
    assert kept["user_id"] == STUDENT.id and kept["scenario_id"] == scenario.id and kept["feedback"]["rating"] == 4
    assert kept["retention_days"] == STUDENT.retention_days
    sent = fake.request["messages"][1]["content"]
    assert scenario.patient_says in sent and "English" in fake.request["messages"][0]["content"]
    assert c.post(f"/cases/{case.id}/scenarios/nope/feedback", json={"answer": "abc"}).status_code == 404
    assert c.post(f"/cases/{case.id}/scenarios/{scenario.id}/feedback", json={"answer": ""}).status_code == 422
