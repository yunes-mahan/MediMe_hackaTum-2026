"""Body language for 3D avatars: fixed values the browser can play, chosen by a text model."""
import json
from types import SimpleNamespace

import pytest

from app.services import body_language
from tests.test_patient_simulation import full_case


class FakeClient:
    def __init__(self, reply: dict):
        self.reply, self.sent = reply, None
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    async def create(self, **kwargs):
        self.sent = kwargs
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(self.reply)))])


@pytest.mark.anyio
async def test_choice_uses_persona_and_words_and_a_strict_schema():
    client = FakeClient({"mood": "angry", "gesture": "handup", "face": "frown"})
    got = await body_language.choose(client, "m", full_case("brandt-copd-smoker"), doctor="Stop smoking!", patient="Hey now.")
    assert (got.mood, got.gesture, got.face) == ("angry", "handup", "frown")
    sent = json.loads(client.sent["messages"][1]["content"])
    assert "Thomas Brandt" in sent["patient"] and sent["doctor_said"] == "Stop smoking!"
    assert client.sent["response_format"]["json_schema"]["strict"] is True


@pytest.mark.anyio
async def test_values_outside_the_lists_are_rejected():
    with pytest.raises(Exception):
        await body_language.choose(FakeClient({"mood": "furious", "gesture": "none", "face": "none"}), "m",
                                   full_case("brandt-copd-smoker"), doctor="", patient="x")


def test_lists_match_the_schema():
    assert body_language.SCHEMA["properties"]["mood"]["enum"] == body_language.MOODS
    assert set(body_language.BodyLanguage.model_fields) == {"mood", "gesture", "face"}


def test_moods_match_the_browser_avatar():
    import re
    from pathlib import Path

    web = (Path(__file__).resolve().parents[2] / "web" / "lib" / "avatar.ts").read_text()
    block = re.search(r"export const MOODS = \[(.*?)\] as const", web, re.S).group(1)
    assert re.findall(r'"([a-z]+)"', block) == body_language.MOODS
