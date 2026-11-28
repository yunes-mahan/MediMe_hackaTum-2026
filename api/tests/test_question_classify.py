"""One classification call gives borrow scope and language per question."""
import asyncio
import json
from types import SimpleNamespace

from app.services import question_classify


class FakeClient:
    def __init__(self, labels):
        content = json.dumps({"labels": labels})
        create = self._create(content)
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=create))

    @staticmethod
    def _create(content):
        async def create(**_kwargs):
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))])

        return create


def test_scope_and_language_per_question():
    client = FakeClient([
        {"n": 0, "borrow_scope": "generic", "language": "de"},
        {"n": 1, "borrow_scope": "company", "language": "other"},
    ])
    items = [("Was ist DAX?", "VW", "BI"), ("Pourquoi VW ?", "VW", "BI"), ("Missing label?", "VW", "BI")]
    labels = asyncio.run(question_classify.classify_questions(client, items))
    assert labels == [("generic", "de"), ("company", None), (None, None)]
    assert asyncio.run(question_classify.classify_borrow_scope(client, items[:1])) == ["generic"]
