"""Extraction of memory notes: several roles, interview language, Good to know, answer tips."""
import asyncio
import json
from types import SimpleNamespace

from app.services import contribution_extract


def question(text, role_index, **extra):
    return {
        "text": text, "language": "de", "role_index": role_index, "answer_tip": None, "type": "technical",
        "asked_in_real_interview": True, "interviewer_names": [], "follow_ups": [], "date": None,
        "note": None, "code": None, "image": None, **extra,
    }


MODEL_OUTPUT = {
    "company_name": "Volkswagen", "company_industry": "Automotive", "company_hq": None, "company_website": None,
    "roles": [
        {"title": "BI  Consultant", "seniority": None},
        {"title": "Data Engineer", "seniority": None},
        {"title": "bi consultant", "seniority": None},  # repeat of role 0
    ],
    "interview_language": "de", "language_source": "stated", "unclear_names": [],
    "insights": [
        {"text": "Sei 5 Minuten vorher da", "kind": "preparation", "role_index": None, "language": "de"},
        {"text": "Grundlagen von Datenpipelines verstehen", "kind": "values", "role_index": 1, "language": "de"},
        {"text": "DAX kennen", "kind": "values", "role_index": 2, "language": "de"},  # -> role 0
        {"text": "x", "kind": "format", "role_index": None, "language": "de"},  # too short
        {"text": "Kurz", "kind": "format", "role_index": 9, "language": "fr"},  # too short anyway
        {"text": "Ein bis zwei Interviewer", "kind": "format", "role_index": 7, "language": "fr"},
    ],
    "questions": [
        question("Wie unterscheidet sich Power BI von Databricks?", 0),
        question("Wie lange bist du schon bei Reply?", None, type="behavioral",
                 answer_tip="Ehrlich antworten, aber nicht betonen, dass man neu ist"),
        question("Wie sieht eine Data Pipeline aus?", 1),
        question("What is DAX used for?", 2, language="en", answer_tip="kurz"),
    ],
}


class FakeClient:
    def __init__(self, output):
        async def create(**_kwargs):
            message = SimpleNamespace(content=json.dumps(output))
            return SimpleNamespace(choices=[SimpleNamespace(message=message, finish_reason="stop")], usage=None)

        self.chat = SimpleNamespace(completions=SimpleNamespace(create=create))


def extract():
    return asyncio.run(contribution_extract.extract_contribution(FakeClient(MODEL_OUTPUT), "notes"))


def test_roles_are_cleaned_and_repeats_merged():
    result = extract()
    assert [r.title for r in result.roles] == ["BI Consultant", "Data Engineer"]
    assert (result.interview_language, result.language_source) == ("de", "stated")


def test_questions_keep_their_role_and_language():
    q = extract().questions
    assert [x.role_index for x in q] == [0, None, 1, 0]  # missing -> all roles, repeat role -> its first
    assert [x.language for x in q] == ["de", "de", "de", "en"]
    assert q[1].answer_tip.startswith("Ehrlich") and q[3].answer_tip is None  # too short


def test_insights_are_capped_cleaned_and_scoped():
    insights = extract().insights
    assert [(i.text, i.role_index) for i in insights] == [
        ("Sei 5 Minuten vorher da", None),
        ("Grundlagen von Datenpipelines verstehen", 1),
        ("DAX kennen", 0),
        ("Ein bis zwei Interviewer", None),  # unknown role -> company
    ]
    assert insights[3].language is None


def test_no_roles_means_no_role_index():
    output = {**MODEL_OUTPUT, "roles": [], "insights": [], "questions": [question("Was ist DAX genau?", 0)]}
    result = asyncio.run(contribution_extract.extract_contribution(FakeClient(output), "notes"))
    assert result.questions[0].role_index is None
