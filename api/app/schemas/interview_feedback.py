"""Pydantic schemas for whole-interview feedback."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

# ---------- Computed in code (facts the model is given, not asked to count) ----------


class DeliveryMetrics(BaseModel):
    """Deterministic delivery measurements from the saved transcript."""

    candidate_turns: int
    candidate_words: int
    candidate_speaking_ms: int = Field(..., description="Sum of candidate turn durations")
    avg_response_latency_ms: int | None = Field(
        None, description="Average pause before a candidate turn (after the interviewer or mid-answer)"
    )
    long_pauses: int = Field(..., description="Pauses before a candidate turn longer than 5 seconds")
    fragmented_turns: int = Field(
        ..., description="Candidate turns that directly follow another candidate turn (answer split by pauses)"
    )
    filler_count: int = Field(..., description="Filler words the transcriber kept (likely an undercount)")
    dont_know_count: int = Field(..., description="Phrases like 'I don't know' / 'keine Ahnung'")


# ---------- Model output ----------


class SectionFeedback(BaseModel):
    """Feedback on one phase of the interview (introduction, candidate questions)."""

    score: int | None = Field(None, ge=1, le=5, description="Null if the phase did not happen")
    feedback: str


class DeliveryFeedback(BaseModel):
    score: int = Field(..., ge=1, le=5)
    observations: list[str]


class FollowUpFeedback(BaseModel):
    """Feedback on one prepared follow-up of a main question."""

    number: int = Field(..., ge=1, description="1-based position among the question's follow-ups")
    asked: bool
    score: int | None = Field(None, ge=1, le=5)
    answer_summary: str
    better_answer_hint: str


class QuestionFeedback(BaseModel):
    """Feedback on one main question frozen on the session."""

    question_id: str
    asked: bool
    relevance: int | None = Field(None, ge=1, le=5, description="Did the answer address the question")
    quality: int | None = Field(None, ge=1, le=5, description="Specificity, structure, examples")
    answer_summary: str
    strengths: list[str]
    gaps: list[str]
    better_answer_hint: str
    # One entry per prepared follow-up, in order (empty in feedback saved before this existed).
    follow_up_feedback: list[FollowUpFeedback] = Field(default_factory=list)


class InterviewFeedback(BaseModel):
    """Structured feedback produced by the model."""

    overall_score: int = Field(..., ge=1, le=5)
    summary: str
    strengths: list[str]
    improvements: list[str]
    introduction: SectionFeedback
    questions: list[QuestionFeedback]
    delivery: DeliveryFeedback
    candidate_questions: SectionFeedback


# ---------- API response (also what is stored on the Session) ----------


class QuestionFeedbackOut(QuestionFeedback):
    """Question feedback enriched with the question itself, for display."""

    position: int
    question_text: str
    # Filled from the session's questions when feedback is shown (also for
    # feedback saved before these fields existed), so the plot can be reviewed.
    image_id: str | None = None
    image_description: str | None = None
    code_snippet: str | None = None
    code_language: str | None = None
    follow_ups: list[str] = Field(default_factory=list)
    # The question bank's wording when the question was translated for this interview.
    original_text: str | None = None


class InterviewFeedbackOut(InterviewFeedback):
    questions: list[QuestionFeedbackOut]  # type: ignore[assignment]


class InterviewFeedbackResponse(BaseModel):
    """Output of POST/GET /session/{session_id}/feedback."""

    session_id: str
    generated_at: datetime
    model: str = Field(..., description="Deployment that produced the feedback")
    language: str
    metrics: DeliveryMetrics
    feedback: InterviewFeedbackOut
