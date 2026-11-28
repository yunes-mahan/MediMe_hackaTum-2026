"""Patient cases: seed files are valid and complete; students never get facts or the solution."""
from fastapi.testclient import TestClient

from app.auth import current_user
from app.graph.driver import get_neo4j_session
from app.graph.seed.cases_loader import load_cases, load_specialties, load_tasks
from app.main import app
from app.routers import cases as router
from app.schemas.patient_case import CaseChart, CaseSummary
from app.schemas.user import UserOut

STUDENT = UserOut(id="s", email="s@x.com", name="S", role="student", status="active")


def test_seeds_are_valid_and_cover_every_specialty_and_task():
    specialties, tasks, cases = load_specialties(), load_tasks(), load_cases()
    assert len(specialties) == 8 and len(tasks) == 7 and len(cases) >= 8
    assert {c.specialty for c in cases} == {s.key for s in specialties}
    assert {t for c in cases for t in c.tasks} == {t.key for t in tasks}
    assert {c.language for c in cases} == {"en"}  # English first; German later as a translation
    # Patients with limited language skills are part of the set.
    assert any(lang.proficiency in ("basic", "poor") and lang.code == c.language
               for c in cases for lang in c.languages)
    for task in tasks:
        assert task.checklist and all(1 <= i.weight <= 3 for i in task.checklist)
    for case in cases:
        disclosures = {f.disclosure for f in case.facts}
        assert "on_ask" in disclosures, case.id
        assert case.solution.key_facts and case.solution.diagnosis, case.id


def test_student_models_have_no_secret_fields():
    for model in (CaseSummary, CaseChart):
        fields = set(model.model_fields)
        assert not fields & {"facts", "solution", "checklist", "simulation", "patient"}, model


def _client(monkeypatch, chart=None):
    async def get_chart(_s, case_id):
        return chart

    async def random_case_id(_s, specialty=None, task=None):
        return "berger-brustenge" if specialty in (None, "innere-medizin") else None

    monkeypatch.setattr(router.repo, "get_chart", get_chart)
    monkeypatch.setattr(router.repo, "random_case_id", random_case_id)
    app.dependency_overrides[get_neo4j_session] = lambda: None
    app.dependency_overrides[current_user] = lambda: STUDENT
    return TestClient(app)


def test_random_and_missing(monkeypatch):
    try:
        client = _client(monkeypatch)
        assert client.get("/cases/random?specialty=innere-medizin").json() == {"id": "berger-brustenge"}
        assert client.get("/cases/random?specialty=chirurgie").status_code == 404
        assert client.get("/cases/nope").status_code == 404
        assert client.get("/cases?specialty=../x").status_code == 422
    finally:
        app.dependency_overrides.clear()
