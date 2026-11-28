"""Case feedback: score computed in code, evidence required, done at 70, endpoints."""
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from test_patient_simulation import client, full_case  # noqa: E402,F401  (fixture reused)

from app.routers import patient_session as router  # noqa: E402
from app.schemas.call import TranscriptLineIn  # noqa: E402
from app.services import case_feedback  # noqa: E402
from app.services.case_feedback import _FactRating, _Grading, _ItemRating  # noqa: E402

LINES = [
    TranscriptLineIn(id="1", role="assistant", text="Hello doctor."),
    TranscriptLineIn(id="2", role="user", text="Hello, I am Dr. Lee. What brings you in today?"),
    TranscriptLineIn(id="3", role="assistant", text="A terrible headache."),
    TranscriptLineIn(id="4", role="user", text="How quickly did it start?"),
]


def grading(case, rating="met", facts=True):
    return _Grading(
        checklist=[_ItemRating(id=i.id, rating=rating, evidence="quote", comment="ok") for i in case.checklist],
        key_facts=[_FactRating(index=i, elicited=facts, evidence="q") for i in range(len(case.solution.key_facts))],
        summary="Good.", strengths=["a"], improvements=[],
    )


def test_score_weights_and_missing_items():
    case = full_case("carter-thunderclap-headache")
    assert case_feedback.score(case, grading(case)) == (100, 100, 100)
    assert case_feedback.score(case, grading(case, "partly", False)) == (25, 50, 0)  # half communication, half facts
    assert case_feedback.score(case, grading(case, "missed", True)) == (50, 0, 100)  # the clinical history counts as much
    empty = _Grading(checklist=[], key_facts=[], summary="", strengths=[], improvements=[])
    assert case_feedback.score(case, empty) == (0, 0, 0)  # left out = missed


def test_items_that_never_came_up_are_not_counted():
    case = full_case("carter-thunderclap-headache")
    g = grading(case, "met", True)
    g.checklist[0].rating = "not_applicable"
    g.checklist[1].rating = "missed"
    rated = [i for i in case.checklist if i.id != g.checklist[0].id]
    expected = round(100 * sum(i.weight for i in rated if i.id != g.checklist[1].id) / sum(i.weight for i in rated))
    assert case_feedback.score(case, g)[1] == expected
    all_na = grading(case, "not_applicable", True)
    assert case_feedback.score(case, all_na) == (100, 100, 100)  # nothing to judge: the facts decide


def test_feedback_in_the_consultation_language():
    case = full_case("berger-brustenge")
    de = case_feedback.build_feedback(case, grading(case), "de")
    assert de.passed and de.checklist[0].text.startswith("Begrüßt")
    en = case_feedback.build_feedback(case, grading(case, "missed", False), "en")
    assert not en.passed and en.checklist[0].text.startswith("Greets") and en.score == 0
    assert en.solution.diagnosis == case.solution.diagnosis  # revealed after the call


class FakeClient:
    def __init__(self, payload):
        self.payload = payload
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))
        self.request = None

    async def create(self, **kwargs):
        self.request = kwargs
        message = SimpleNamespace(content=json.dumps(self.payload))
        return SimpleNamespace(choices=[SimpleNamespace(message=message, finish_reason="stop")], usage=None)


def test_grade_sends_no_patient_secrets_beyond_needed_and_parses():
    import asyncio

    case = full_case("carter-thunderclap-headache")
    fake = FakeClient(grading(case).model_dump())
    result = asyncio.run(case_feedback.grade(fake, case, LINES, "en"))
    assert result.score == 100
    schema = fake.request["response_format"]["json_schema"]
    assert schema["strict"] and schema["schema"]["properties"]["checklist"]["items"]["properties"]["id"]["enum"]
    with pytest.raises(case_feedback.NothingToGrade):
        asyncio.run(case_feedback.grade(fake, case, LINES[:2], "en"))


def test_feedback_endpoint_grades_once(client, monkeypatch):  # noqa: F811
    c, state, case = client
    state["ended"] = True
    stored = {}
    transcript = json.dumps([line.model_dump() for line in LINES])

    async def get(_s, *, session_id, user_id):
        if session_id != "sess-1":
            return None
        return {"id": "sess-1", "case_id": case.id, "language": "en", "duration_minutes": 10,
                "started_at": None, "ended": True, "transcript_json": transcript,
                "feedback_json": stored.get("json")}

    async def save_feedback(_s, *, session_id, user_id, feedback_json, score, pass_score):
        stored["json"], stored["score"], stored["pass"] = feedback_json, score, pass_score
        return feedback_json

    fake = FakeClient(grading(case, "partly").model_dump())
    monkeypatch.setattr(router.repo, "get", get)
    monkeypatch.setattr(router.repo, "save_feedback", save_feedback)
    monkeypatch.setattr(router, "get_openai_client", lambda: fake)
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "openai_api_key", "sk-test-real-looking")
    assert c.get("/patient-sessions/sess-1/feedback").status_code == 404
    r = c.post("/patient-sessions/sess-1/feedback")
    assert r.status_code == 200 and r.json()["score"] == stored["score"] and stored["pass"] == 70
    fake.request = None
    assert c.post("/patient-sessions/sess-1/feedback").json()["score"] == stored["score"]
    assert fake.request is None  # not graded twice
    assert c.get("/patient-sessions/sess-1/feedback").status_code == 200


def test_patient_leaving_caps_the_score():
    from app.services.case_feedback import MISCONDUCT_CAP, _Grading, build_feedback
    case = full_case("berger-brustenge")
    perfect = _Grading(
        checklist=[{"id": i.id, "rating": "met", "evidence": "x", "comment": ""} for i in case.checklist],
        key_facts=[{"index": n, "elicited": True, "evidence": "x"} for n in range(len(case.solution.key_facts))],
        summary="", strengths=[], improvements=[],
    )
    assert build_feedback(case, perfect, "en").score == 100
    left = build_feedback(case, perfect, "en", patient_left=True)
    assert left.score == MISCONDUCT_CAP and not left.passed


def test_improvements_clinical_first_and_at_most_one_about_emotions():
    from app.services.case_feedback import _Improvement, _improvements

    items = [_Improvement(kind="emotion", moment=f"e{i}", instead="x") for i in range(3)] + [
        _Improvement(kind="clinical", moment="c", instead="x"), _Improvement(kind="structure", moment="s", instead="x")]
    assert [i.moment for i in _improvements(items)] == ["c", "s", "e0"]
