"""Pydantic schemas for the catalog endpoints (industries, companies, roles)."""
from __future__ import annotations

from pydantic import BaseModel, Field

from app.schemas.good_to_know import GoodToKnowItem  # noqa: F401  (re-exported for the catalog router)
from app.schemas.session import InterviewerContext, QuestionOut


class CompanyOut(BaseModel):
    """A company as returned by GET /catalog/companies."""

    name: str = Field(..., description="Unique company name")
    industry: str | None = Field(None, description="Industry name, if known")
    website: str | None = None
    hq: str | None = None


class CompanySearchOut(BaseModel):
    """Output of GET /catalog/companies/search."""

    companies: list[CompanyOut]
    has_more: bool = Field(..., description="More matches exist; refine the query")


class RoleOut(BaseModel):
    """A role at a company."""

    id: str
    title: str
    seniority: str | None = None
    description: str | None = None
    skills: list[str] = Field(default_factory=list, description="Skills colleagues shared on this role")


class ProjectOut(BaseModel):
    """A project under a role."""

    id: str
    name: str
    focus: str | None = None
    tech_stack: list[str] = Field(default_factory=list)


class InterviewerOut(BaseModel):
    """An interviewer at a company."""

    id: str
    name: str
    title: str | None = None
    notes: str | None = None
    persona_name: str | None = Field(None, description="Linked persona's display name")


class RoleQuestionsOut(BaseModel):
    """Ranked questions for browsing in Practice. Read-only: creates no session."""

    role_id: str
    role_title: str
    company_name: str
    interviewer: InterviewerContext | None
    questions: list[QuestionOut]
    total_own: int | None = Field(
        None, description="All questions of the role, its projects and the company's for all roles"
    )

