"""Contribution bundle: several roles, Good to know entries, limits."""
import pytest
from pydantic import ValidationError

from app.schemas.contribute import BundleIn, QuestionDraft, TipIn

COMPANY = {"existing": "Volkswagen"}
ROLE = {"role": {"existing_id": "r1"}}
QUESTION = {"text": "What is DAX used for in Power BI?", "type": "technical"}


def test_two_role_groups_with_tips():
    body = BundleIn(
        company=COMPANY,
        roles=[
            {**ROLE, "questions": [QUESTION], "tips": [{"text": "Know the basics of DAX", "kind": "values"}]},
            {"role": {"new": {"title": "Data Engineer"}}},
        ],
        company_tips=[{"text": "Be there 5 minutes early"}],
        interview_language="de",
    )
    assert len(body.roles) == 2
    assert body.company_tips[0].kind == "preparation"  # default kind


def test_at_least_one_role_and_at_most_five():
    with pytest.raises(ValidationError):
        BundleIn(company=COMPANY, roles=[])
    with pytest.raises(ValidationError):
        BundleIn(company=COMPANY, roles=[{**ROLE, "questions": [QUESTION]}] * 6)


def test_empty_submission_is_refused():
    with pytest.raises(ValidationError, match="nothing to save"):
        BundleIn(company=COMPANY, roles=[ROLE])


def test_company_tip_alone_is_enough():
    assert BundleIn(company=COMPANY, roles=[ROLE], company_tips=[{"text": "Mostly culture fit"}])


def test_question_limit_counts_all_groups():
    with pytest.raises(ValidationError, match="at most 50 questions"):
        BundleIn(company=COMPANY, roles=[{**ROLE, "questions": [QUESTION] * 30}] * 2)


def test_tip_and_answer_tip_limits():
    with pytest.raises(ValidationError):
        TipIn(text="x" * 301)
    with pytest.raises(ValidationError):
        TipIn(text="Fine text", kind="gossip")
    q = QuestionDraft(**QUESTION, language="de", answer_tip="  Answer honestly,   briefly  ")
    assert q.answer_tip == "Answer honestly, briefly" and q.language == "de"
    with pytest.raises(ValidationError):
        QuestionDraft(**QUESTION, language="fr")
