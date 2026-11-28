"""Pydantic schemas for the session endpoints."""
from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.graph.keys import skill_key
from app.schemas.good_to_know import GoodToKnowItem
from app.schemas.language import Language, LanguageSource


# Selectable interview lengths. Azure ends a voice session after 30 minutes.
InterviewMinutes = Literal[5, 15, 20, 30]

class SessionStartRequest(BaseModel):
    """Input to POST /session/start."""

    role_id: str = Field(..., description="ID of the Role the user is practicing for")
    project_id: str | None = Field(
        None, description="Optional project under the role for project-specific questions"
    )
    interviewer_id: str | None = Field(
        None, description="Optional interviewer to bias questions toward"
    )
    question_limit: int = Field(5, ge=1, le=20, description="How many questions to return")
    duration_minutes: InterviewMinutes | None = Field(
        None,
        description="Interview length. Set: questions are planned for the time and the "
        "interviewer stops asking new ones 1 minute before the end; question_limit is ignored",
    )
    language: Language | None = Field(
        None,
        description="Interview language. If omitted, resolved from interviewer / project / role / company",
    )
    project_context: str | None = Field(
        None,
        max_length=3000,
        description="What the candidate knows about the job/project (notes or a pasted posting)",
    )
    skills: list[Annotated[str, Field(min_length=1, max_length=60)]] = Field(
        default_factory=list,
        max_length=20,
        description="Skills and technologies the job needs; steer selection and follow-ups",
    )
    save_skills_to_role: bool = Field(
        False, description="Also add `skills_to_share` to the role, so colleagues' interviews use them"
    )
    skills_to_share: list[Annotated[str, Field(min_length=1, max_length=60)]] = Field(
        default_factory=list,
        max_length=20,
        description="Subset of skills to share (the form excludes the project's own technologies)",
    )
    save_as_project: "SaveProjectIn | None" = Field(
        None, description="Also save these details as a new project of the role"
    )

    @model_validator(mode="after")
    def _clean_context(self):
        self.project_context = " ".join((self.project_context or "").split()) or None
        unique: dict[str, str] = {}
        for skill in (" ".join(x.split()) for x in self.skills):
            if skill:
                unique.setdefault(skill_key(skill), skill)  # "Azure Open AI" == "azure openai"
        self.skills = list(unique.values())
        if self.save_as_project and self.project_id:
            raise ValueError("a project is already selected")
        if self.save_skills_to_role and not self.skills_to_share:
            raise ValueError("choose skills to save them to the role")
        return self


class SaveProjectIn(BaseModel):
    """Project details the candidate chose to share (typed or extracted from a document)."""

    model_config = ConfigDict(extra="forbid")

    name: Annotated[str, Field(min_length=1, max_length=100)]
    focus: Annotated[str | None, Field(max_length=200)] = None
    tech_stack: list[Annotated[str, Field(min_length=1, max_length=40)]] = Field(
        default_factory=list, max_length=20
    )


class BorrowedFrom(BaseModel):
    """Set when a question comes from the same job at another company."""

    company: str
    role_title: str


class QuestionOut(BaseModel):
    """A single question in a session."""

    id: str
    text: str
    type: str
    difficulty: int | None = None
    source_level: str = Field(..., description="'Role', 'Project' or 'Company' (asked in all roles)")
    source: Literal["real_interview", "contributed", "web"] = Field(
        "contributed", description="Provenance; 'web' = found online, unverified"
    )
    source_urls: list[str] = Field(default_factory=list, description="Where a web question was found")
    borrowed_from: BorrowedFrom | None = Field(
        None, description="This role had too few questions; asked for the same job elsewhere"
    )
    image_id: str | None = Field(None, description="Image the question refers to (GET /images/{id})")
    image_description: str | None = None
    code_snippet: str | None = Field(None, description="Code shown with the question, verbatim")
    code_language: str | None = None
    follow_ups: list[str] = Field(default_factory=list, description="Asked right after it, in order")
    language: str | None = Field(None, description="Language the question is written in; None = not known")
    total_reports: int = Field(..., description="How often this question has been reported overall")
    asked_by_this_interviewer: int = Field(
        ...,
        description="How often the picked interviewer specifically asked it",
    )


class SessionQuestion(BaseModel):
    """A question frozen on a session via (:Session)-[:INCLUDES {position}]->(:Question)."""

    id: str
    text: str
    type: str | None = None
    position: int = Field(..., ge=1, description="1-based order in the interview")
    image_id: str | None = None
    image_description: str | None = None
    code_snippet: str | None = None
    code_language: str | None = None
    follow_ups: list[str] = Field(default_factory=list)
    # Set when the question was translated into the interview language for this
    # interview: text/follow_ups are then as asked, this is the bank's wording.
    original_text: str | None = None


class InterviewerContext(BaseModel):
    """Interviewer info returned with the session (null if none was picked)."""

    id: str
    name: str
    title: str | None = None
    notes: str | None = None
    persona_name: str | None = None
    persona_system_prompt: str | None = Field(
        None, description="The persona's system prompt — fed to the Realtime API"
    )
    voice: str | None = Field(
        None, description="'female' / 'male' voice for this interviewer; never inferred from the name"
    )


class InterviewerDisplay(BaseModel):
    """Who the candidate sees and hears (a real interviewer or an invented one)."""

    name: str
    title: str
    voice_gender: Literal["female", "male"]


class SessionInfo(BaseModel):
    """Output of GET /session/{session_id}: what the pre-join screen shows."""

    session_id: str
    company_name: str
    role_id: str
    role_title: str
    language: Language
    interviewer: InterviewerDisplay
    question_count: int
    duration_minutes: int | None = Field(None, description="Planned length; None = fixed questions")
    ended: bool
    good_to_know: list[GoodToKnowItem] = Field(
        default_factory=list, description="What colleagues shared about the company and role, most reported first"
    )


class SessionStartResponse(BaseModel):
    """Output of POST /session/start."""

    session_id: str
    created_at: datetime
    role_id: str
    project_id: str | None
    language: Language
    language_source: LanguageSource
    interviewer: InterviewerContext | None
    interviewer_display: InterviewerDisplay
    questions: list[QuestionOut]


# ---------- Ending a session ----------

EndReason = Literal["completed", "user_left", "connection_lost"]


class TranscriptLineIn(BaseModel):
    """One turn of the live interview, as recorded by the browser."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(..., max_length=100, description="Realtime conversation item id")
    role: Literal["user", "assistant"]
    text: str = Field(..., max_length=10_000)
    interrupted: bool = False
    started_at_ms: int | None = Field(None, ge=0, description="ms since the call connected")
    ended_at_ms: int | None = Field(None, ge=0)


class SessionEndRequest(BaseModel):
    """Input to POST /session/{session_id}/end."""

    model_config = ConfigDict(extra="forbid")

    end_reason: EndReason = Field(
        ...,
        description="'completed' = interviewer ended it, 'user_left' = candidate left, "
        "'connection_lost' = the voice connection dropped (network, or Azure's 30-minute limit)",
    )
    duration_ms: int = Field(..., ge=0, le=4 * 60 * 60 * 1000, description="Call length")
    transcript: list[TranscriptLineIn] = Field(..., max_length=1000)


class SessionEndResponse(BaseModel):
    """Output of POST /session/{session_id}/end."""

    session_id: str
    ended_at: datetime
    end_reason: EndReason
    already_ended: bool = Field(
        ..., description="True if an earlier call already saved this session; nothing was changed"
    )
