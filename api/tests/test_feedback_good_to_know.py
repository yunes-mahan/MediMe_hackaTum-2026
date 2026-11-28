"""Feedback uses what colleagues shared: company values and answer tips, as data."""
from app.schemas.feedback import FeedbackRequest
from app.schemas.session import SessionQuestion
from app.services import feedback, interview_feedback
from app.services.interview_feedback import DeliveryMetrics, compute_metrics


def practice_prompt(tips):
    req = FeedbackRequest(question_id="q1", question_text="Wie lange bist du schon bei Reply?",
                          answer_text="Seit gestern.", role_id="r1")
    return feedback._build_user_prompt(req, tips)


def test_practice_prompt_with_and_without_answer_tips():
    text = practice_prompt(["Ehrlich antworten, aber nicht betonen, dass man neu ist"])
    assert "<answer_tips>\n- Ehrlich antworten, aber nicht betonen, dass man neu ist\n</answer_tips>" in text
    assert "answer_tips" not in practice_prompt([]) and "answer_tips" not in practice_prompt(None)
    assert "colleagues' advice" in feedback.SYSTEM_PROMPT


def interview_prompt(values=None, tips=None):
    questions = [SessionQuestion(id="q1", position=1, text="Stell dich bitte vor.", type="behavioral")]
    return interview_feedback._build_user_prompt(
        lines=[], language="de", company_name="Volkswagen", role_title="BI", questions=questions,
        metrics=compute_metrics([], "de"), company_values=values, answer_tips=tips,
    )


def test_interview_prompt_with_values_and_tips():
    text = interview_prompt(["A confident first impression matters most"], {"q1": ["Keep it under two minutes"]})
    assert "<company_values>\n- A confident first impression matters most\n</company_values>" in text
    assert "answer tip from colleagues: Keep it under two minutes" in text


def test_interview_prompt_without():
    text = interview_prompt()
    assert "company_values" not in text and "answer tip" not in text
    assert isinstance(compute_metrics([], "de"), DeliveryMetrics)
