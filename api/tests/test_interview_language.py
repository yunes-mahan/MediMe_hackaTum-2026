"""Interviews in German/Italian: translated questions, fitting voices, rules in the language itself."""
import asyncio
import json
import random
from types import SimpleNamespace

from app.schemas.session import QuestionOut, SessionQuestion
from app.services import question_translate
from app.services.interviewer_identity import VOICES_BY_LANGUAGE, choose_identity
from app.services.system_prompt import build_interview_system_prompt


def q(qid, text, language, follow_ups=()):
    return QuestionOut(id=qid, text=text, type="technical", source_level="Role", follow_ups=list(follow_ups),
                       language=language, total_reports=1, asked_by_this_interviewer=0)


class FakeClient:
    def __init__(self, items=None, error=None):
        self.calls = []

        async def create(**kwargs):
            self.calls.append(kwargs)
            if error:
                raise error
            content = json.dumps({"items": items})
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))])

        self.chat = SimpleNamespace(completions=SimpleNamespace(create=create))


def test_only_other_languages_are_translated():
    client = FakeClient([{"id": "q1", "text": "Was ist ein Terraform-Modul?", "follow_ups": ["Wie bindest du es ein?"]}])
    out = asyncio.run(question_translate.translate_questions(
        client, [q("q1", "What is a Terraform module?", "en", ["How do you include it?"]), q("q2", "Was ist DAX?", "de")], "de"))
    assert out == {"q1": ("Was ist ein Terraform-Modul?", ["Wie bindest du es ein?"])}
    assert "q2" not in client.calls[0]["messages"][1]["content"]  # already German: not sent


def test_nothing_to_translate_makes_no_call():
    client = FakeClient([])
    assert asyncio.run(question_translate.translate_questions(client, [q("q2", "Was ist DAX?", "de")], "de")) == {}
    assert client.calls == []


def test_errors_and_incomplete_answers_keep_the_originals():
    assert asyncio.run(question_translate.translate_questions(
        FakeClient(error=RuntimeError("down")), [q("q1", "What is DAX?", "en")], "de")) == {}
    # A follow-up missing in the answer: the whole question stays original.
    client = FakeClient([{"id": "q1", "text": "Was ist DAX?", "follow_ups": []}, {"id": "x", "text": "?", "follow_ups": []}])
    assert asyncio.run(question_translate.translate_questions(
        client, [q("q1", "What is DAX?", None, ["Why?"])], "de")) == {}


def test_german_and_italian_use_only_the_natural_voices():
    for language in ("de", "it"):
        for seed in range(30):
            identity = choose_identity(language, None, random.Random(seed))
            assert identity.voice in VOICES_BY_LANGUAGE[language][identity.voice_gender]
    english = {choose_identity("en", None, random.Random(s)).voice for s in range(60)}
    assert len(english) > 2


def test_language_rules_come_first_in_the_language_itself():
    prompt = build_interview_system_prompt(
        company_name="VW", company_industry=None, company_hq=None, company_website=None, role_title="BI",
        interviewer=None, interviewer_name="Anna Weber", interviewer_title="Lead",
        questions=[SessionQuestion(id="q1", position=1, text="Was ist DAX?")], language="de",
    )
    assert prompt.startswith("Sprich ausschließlich Deutsch")
