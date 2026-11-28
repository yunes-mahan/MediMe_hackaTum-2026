"""Admin view of the question bank."""
from __future__ import annotations

from datetime import datetime

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, HttpUrl

from app.schemas.contribute import (
    MAX_FOLLOW_UPS,
    FollowUpText,
    LongText,
    Name,
    QuestionText,
    QuestionType,
    Seniority,
    ShortText,
    TipKind,
    TipText,
)
from app.schemas.language import Language
from app.services.question_classify import BorrowScope


class KnowledgeOverview(BaseModel):
    industries: int
    companies: int
    roles: int
    interviewers: int
    questions: int
    questions_by_source: dict[str, int]
    questions_by_type: dict[str, int]


class AdminQuestion(BaseModel):
    id: str
    text: str
    type: str | None
    difficulty: int | None
    source: str
    borrow_scope: str | None
    language: str | None = None
    follow_ups: list[str]
    has_image: bool
    has_code: bool
    company: str
    role_id: str | None = Field(None, description="None = asked in all roles of the company")
    role_title: str | None = None
    reports: int
    updated_at: datetime | None = None


class AdminQuestionPage(BaseModel):
    items: list[AdminQuestion]
    total: int
    page: int
    page_size: int


class AdminCompany(BaseModel):
    name: str
    industry: str | None
    website: str | None
    hq: str | None
    roles: int
    questions: int


class AdminRole(BaseModel):
    id: str
    title: str
    seniority: str | None
    description: str | None
    company: str
    questions: int
    interviewers: int


class AdminInterviewer(BaseModel):
    id: str
    name: str
    title: str | None
    company: str | None
    questions: int


class GraphNode(BaseModel):
    id: str
    kind: str
    label: str
    ref: str
    type: str | None = None


class GraphEdge(BaseModel):
    source: str
    target: str
    type: str


class KnowledgeGraph(BaseModel):
    nodes: list[GraphNode]
    edges: list[GraphEdge]
    truncated: bool
    total_nodes: int


# ---------- Editing (only the fields sent are changed) ----------

class QuestionEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: QuestionText | None = None
    type: QuestionType | None = None
    difficulty: int | None = Field(None, ge=1, le=5)
    follow_ups: list[FollowUpText] | None = Field(None, max_length=MAX_FOLLOW_UPS)
    borrow_scope: BorrowScope | None = None
    language: Language | None = None


class CompanyEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Name | None = None
    industry: Annotated[str | None, Field(max_length=60)] = None
    website: HttpUrl | None = None
    hq: ShortText = None


class RoleEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Name | None = None
    seniority: Seniority | None = None
    description: LongText = None


class InterviewerEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Name | None = None
    title: ShortText = None


# ---------- Good to know ----------

class AdminTip(BaseModel):
    id: str
    text: str
    kind: TipKind
    language: str | None
    times_reported: int
    company: str
    role_id: str | None = Field(None, description="None = for the whole company")
    role_title: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


class TipEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: TipText | None = None
    kind: TipKind | None = None
