"""Pydantic schemas for the feedback endpoint."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.contribute import CodeLanguage, CodeSnippet


class FeedbackRequest(BaseModel):
    """Input to POST /feedback/text."""

    question_id: str = Field(..., description="ID of the question being answered")
    question_text: str = Field(..., description="The question itself (passed through for context)")
    main_question: str | None = Field(
        None, max_length=1000, description="Set when question_text is a follow-up of this question"
    )
    image_description: str | None = Field(
        None, max_length=600, description="What the question's image shows, if it has one"
    )
    code_snippet: CodeSnippet = Field(None, description="Code the question shows, verbatim")
    code_language: CodeLanguage | None = None
    answer_text: str = Field(..., min_length=1, description="The candidate's written answer")
    role_id: str = Field(..., description="Role being prepared for")
    role_title: str | None = Field(None, description="Human-readable role title")
    company_name: str | None = Field(None, description="Company context")
    interviewer_persona_prompt: str | None = Field(
        None,
        description="Persona system prompt of the chosen interviewer, if any",
    )
    answer_mode: Literal["text", "voice"] = Field(
        "text", description="'voice' = spoken and machine-transcribed"
    )


class FeedbackResponse(BaseModel):
    """Structured feedback from the model."""

    overall_score: int = Field(..., ge=1, le=5, description="1 (poor) to 5 (excellent)")
    summary: str = Field(..., description="One-sentence verdict")
    strengths: list[str] = Field(default_factory=list, description="What the answer did well")
    gaps: list[str] = Field(default_factory=list, description="What was missing or weak")
    suggested_next_line: str = Field(
        ...,
        description="One concrete sentence the candidate could add to improve the answer",
    )
