"""The signed-in person's progress across their kept live interviews, from the AI reports."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

# Display order; anything else (missing or unknown type) is grouped as "other".
QUESTION_TYPES = ("behavioral", "technical", "case", "system_design")
RELIABLE_FROM = 3


class TypeScore(BaseModel):
    type: str
    answered: int
    relevance: float | None = Field(None, description="Average 1 to 5, null = no answered question")
    quality: float | None = None
    score: float | None = Field(None, description="Mean of relevance and quality")


class PhaseScores(BaseModel):
    introduction: float | None = None
    delivery: float | None = None
    candidate_questions: float | None = None


class TrendPoint(BaseModel):
    session_id: str
    started_at: datetime
    company_name: str | None = None
    overall_score: int


class WeakQuestion(BaseModel):
    session_id: str
    started_at: datetime
    company_name: str | None = None
    question_text: str
    type: str
    relevance: int
    quality: int


class ProgressOut(BaseModel):
    interviews: int
    questions_answered: int
    by_type: list[TypeScore]
    weakest_type: str | None = None
    phases: PhaseScores
    trend: list[TrendPoint] = Field(..., description="Oldest first")
    lowest: list[WeakQuestion] = Field(..., description="Up to 3, lowest score first")
    reliable: bool = Field(..., description=f"At least {RELIABLE_FROM} interviews counted")
