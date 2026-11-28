"""Body language of a patient shown as a 3D avatar: mood, hand gesture and facial reaction for what they say.

The voice model only talks; a small text model picks the body language from the patient's words (and the
doctor's last words), in parallel with the voice, so answers are not delayed. The values are fixed lists the
browser avatar can play.
"""
from __future__ import annotations

import json
from typing import Literal

from openai import AsyncOpenAI
from pydantic import BaseModel

from app.schemas.patient_case import CaseFull

MOODS = [
    "neutral", "happy", "relieved", "irritated", "angry", "defensive", "skeptical",
    "shy", "worried", "sad", "fear", "pain", "tired", "disgust",
]
GESTURES = ["none", "shrug", "handup", "index", "thumbup", "thumbdown", "side"]
FACES = ["none", "nod", "head_shake", "smile", "laugh", "frown", "roll_eyes", "thinking", "grimace", "shocked", "sad"]


class BodyLanguage(BaseModel):
    mood: Literal["neutral", "happy", "relieved", "irritated", "angry", "defensive", "skeptical",
                  "shy", "worried", "sad", "fear", "pain", "tired", "disgust"]
    gesture: Literal["none", "shrug", "handup", "index", "thumbup", "thumbdown", "side"]
    face: Literal["none", "nod", "head_shake", "smile", "laugh", "frown", "roll_eyes", "thinking", "grimace",
                  "shocked", "sad"]


SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "mood": {"type": "string", "enum": MOODS},
        "gesture": {"type": "string", "enum": GESTURES},
        "face": {"type": "string", "enum": FACES},
    },
    "required": ["mood", "gesture", "face"],
}

SYSTEM = """You direct the body language of a simulated patient in a video consultation with a medical student.
Given who the patient is, what the doctor just said and what the patient is saying now, choose:
- mood: the patient's feeling while saying it, true to the personality:
  neutral (calm, matter-of-fact), happy (cheerful, joking), relieved (worry eased, feels understood),
  irritated (annoyed, impatient), angry (strong anger, feels attacked), defensive (guarded, justifying himself,
  refusing blame), skeptical (doubting what the doctor says), shy (embarrassed, awkward, admitting something
  uncomfortable), worried (anxious, uneasy), sad (low, grieving), fear (frightened), pain (hurting right now),
  tired (exhausted, out of breath), disgust (repelled).
- gesture: a hand gesture when the words carry one: shrug (not knowing, "whatever", playing it down), side
  (waving it off, brushing a worry aside), handup (stop, enough, refusing a lecture), index (insisting, making
  a point), thumbup (fine, agreed), thumbdown (bad, no good). Otherwise none.
- face: a short reaction: nod (agreeing), head_shake (disagreeing), smile or laugh (a joke, relief), frown,
  roll_eyes, thinking (trying to remember), grimace (pain), shocked (bad news), sad. Often none."""


def _persona(case: CaseFull) -> str:
    p = case.patient
    return (
        f"{p.name}, {p.age}. Emotional state: {p.emotional_state}. Speaks: {p.speech_style}. "
        f"How the mood changes: {p.mood_shift or 'not specified'}."
    )


async def choose(client: AsyncOpenAI, model: str, case: CaseFull, *, doctor: str, patient: str) -> BodyLanguage:
    response = await client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": json.dumps(
                {"patient": _persona(case), "doctor_said": doctor, "patient_says": patient}, ensure_ascii=False
            )},
        ],
        response_format={"type": "json_schema", "json_schema": {"name": "body_language", "strict": True, "schema": SCHEMA}},
        temperature=0.3,
        max_tokens=60,
    )
    return BodyLanguage.model_validate_json(response.choices[0].message.content or "{}")
