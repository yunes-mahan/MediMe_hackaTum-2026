"""Interview language allowlist, shared by session, catalog and prompt code."""
from __future__ import annotations

from typing import Literal, get_args

from pydantic import BaseModel, Field

# ISO 639-1 codes. Extend here (and in web/lib/api.ts) to support more languages.
Language = Literal["en", "de", "it"]
SUPPORTED_LANGUAGES: tuple[str, ...] = get_args(Language)
DEFAULT_LANGUAGE: Language = "en"

LANGUAGE_NAMES: dict[str, str] = {
    "en": "English",
    "de": "German",
    "it": "Italian",
}

# Where a resolved language came from, most specific first.
LanguageSource = Literal["user", "interviewer", "project", "role", "company", "default"]


class LanguageDefaultOut(BaseModel):
    """Suggested interview language for a role / project / interviewer combination."""

    language: Language
    source: LanguageSource = Field(
        ..., description="Which node the language was taken from, or 'default'"
    )
