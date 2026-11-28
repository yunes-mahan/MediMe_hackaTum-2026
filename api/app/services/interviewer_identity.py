"""Who the candidate sees and hears in a live interview: name, title, voice.

- A selected interviewer keeps their name and title. Their voice follows the
  optional Interviewer.voice field ("female" / "male"); it is never inferred
  from the name. Unset -> random 50/50.
- No interviewer selected -> a random common name for the interview language,
  matching a random 50/50 voice, with a generic title.

Chosen once at session start and stored on the Session, so a reconnect keeps it.
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Literal

from app.schemas.language import Language
from app.schemas.session import InterviewerContext

VoiceGender = Literal["female", "male"]

# gpt-realtime voices grouped by how they sound (all verified on our deployment).
# The API does not label voices; adjust here if a voice sounds wrong.
VOICES: dict[VoiceGender, list[str]] = {
    "female": ["marin", "coral", "shimmer"],
    "male": ["cedar", "ash", "echo"],
}

# Outside English only the newest voices sound natural; the others keep an
# English accent in German and Italian.
VOICES_BY_LANGUAGE: dict[str, dict[VoiceGender, list[str]]] = {
    "de": {"female": ["marin"], "male": ["cedar"]},
    "it": {"female": ["marin"], "male": ["cedar"]},
}


def _voices(language: str, gender: VoiceGender) -> list[str]:
    return VOICES_BY_LANGUAGE.get(language, VOICES)[gender]


DEFAULT_TITLE = "Hiring Manager"

# Common names per interview language. Invented interviewers only; shown like a
# Teams/Zoom display name ("First Last").
_FIRST: dict[str, dict[VoiceGender, list[str]]] = {
    "en": {
        "female": ["Emma", "Sarah", "Laura", "Olivia", "Hannah", "Rachel"],
        "male": ["James", "Daniel", "David", "Michael", "Thomas", "Ryan"],
    },
    "de": {
        "female": ["Anna", "Laura", "Julia", "Katharina", "Lisa", "Miriam"],
        "male": ["Thomas", "Michael", "Jonas", "Lukas", "Markus", "Felix"],
    },
    "it": {
        "female": ["Giulia", "Chiara", "Francesca", "Sara", "Elena", "Martina"],
        "male": ["Marco", "Luca", "Matteo", "Davide", "Simone", "Alessandro"],
    },
}
_LAST: dict[str, list[str]] = {
    "en": ["Taylor", "Walker", "Clarke", "Wilson", "Brown", "Turner"],
    "de": ["Müller", "Schmidt", "Weber", "Becker", "Hoffmann", "Wagner"],
    "it": ["Rossi", "Bianchi", "Romano", "Colombo", "Ricci", "Greco"],
}


@dataclass(frozen=True)
class InterviewerIdentity:
    name: str
    title: str
    voice: str
    voice_gender: VoiceGender
    invented: bool  # True = no real interviewer was selected


def choose_identity(
    language: Language,
    interviewer: InterviewerContext | None,
    rng: random.Random | None = None,
) -> InterviewerIdentity:
    rng = rng or random.SystemRandom()
    if interviewer is not None:
        gender: VoiceGender = (
            interviewer.voice if interviewer.voice in VOICES else rng.choice(["female", "male"])
        )
        return InterviewerIdentity(
            name=interviewer.name,
            title=interviewer.title or DEFAULT_TITLE,
            voice=rng.choice(_voices(language, gender)),
            voice_gender=gender,
            invented=False,
        )
    gender = rng.choice(["female", "male"])
    first = rng.choice(_FIRST[language][gender])
    last = rng.choice(_LAST[language])
    return InterviewerIdentity(
        name=f"{first} {last}",
        title=DEFAULT_TITLE,
        voice=rng.choice(_voices(language, gender)),
        voice_gender=gender,
        invented=True,
    )
