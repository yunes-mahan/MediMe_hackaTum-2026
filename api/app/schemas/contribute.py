"""Pydantic schemas for contributions (user-added catalog data)."""
from __future__ import annotations

import datetime as dt
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    field_validator,
    model_validator,
)

from app.schemas.language import Language

Seniority = Literal["Intern", "Junior", "Mid", "Senior", "Lead", "Principal"]
QuestionType = Literal["behavioral", "technical", "system_design", "case"]
# Provenance, ranked: real_interview > contributed > web. Contributors can't set "web".
QuestionSource = Literal["real_interview", "contributed", "web"]
EntityKind = Literal["company", "role", "project", "interviewer", "question"]
# Code shown with a question (e.g. "explain this function"); text only, never run.
CodeLanguage = Literal["python", "javascript", "typescript", "java", "csharp", "sql", "bash", "other"]
# Good to know: what they value, how the interview runs, how to prepare.
TipKind = Literal["values", "format", "preparation"]
CODE_MAX_CHARS = 4000
CODE_MAX_LINES = 120


def _clean(value: str) -> str:
    """Trim and collapse internal whitespace; reject blank."""
    cleaned = " ".join(value.split())
    if not cleaned:
        raise ValueError("must not be blank")
    return cleaned


def _clean_optional(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = " ".join(value.split())
    return cleaned or None


def clean_code(value: str | None) -> str | None:
    """Keep code exactly, except line endings, trailing spaces and blank edges.

    Indentation and blank lines inside the code are kept: in Python they carry meaning.
    """
    if value is None:
        return None
    lines = [line.rstrip() for line in value.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    while lines and not lines[0]:
        lines.pop(0)
    while lines and not lines[-1]:
        lines.pop()
    code = "\n".join(lines)
    if not code:
        return None
    if len(code) > CODE_MAX_CHARS:
        raise ValueError(f"code must be at most {CODE_MAX_CHARS} characters")
    if len(lines) > CODE_MAX_LINES:
        raise ValueError(f"code must be at most {CODE_MAX_LINES} lines")
    return code


CodeSnippet = Annotated[str | None, AfterValidator(clean_code)]

Name = Annotated[str, Field(min_length=1, max_length=100), AfterValidator(_clean)]
QuestionText = Annotated[str, Field(min_length=10, max_length=1000), AfterValidator(_clean)]
FollowUpText = Annotated[str, Field(min_length=5, max_length=1000), AfterValidator(_clean)]
ShortText = Annotated[str | None, Field(max_length=200), AfterValidator(_clean_optional)]
LongText = Annotated[str | None, Field(max_length=2000), AfterValidator(_clean_optional)]
TipText = Annotated[str, Field(min_length=5, max_length=300), AfterValidator(_clean)]


class _In(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CompanyIn(_In):
    name: Name
    industry: Annotated[str | None, Field(max_length=60), AfterValidator(_clean_optional)] = None
    website: HttpUrl | None = None
    hq: ShortText = None
    language: Language | None = None


class RoleIn(_In):
    title: Name
    seniority: Seniority | None = None
    description: LongText = None
    language: Language | None = None


class ProjectIn(_In):
    name: Name
    focus: ShortText = None
    tech_stack: list[Annotated[str, Field(min_length=1, max_length=40), AfterValidator(_clean)]] = Field(
        default_factory=list, max_length=20
    )
    language: Language | None = None

    @field_validator("tech_stack")
    @classmethod
    def _dedupe(cls, v: list[str]) -> list[str]:
        return list(dict.fromkeys(v))


class InterviewerIn(_In):
    name: Name
    title: ShortText = None
    notes: LongText = None
    linkedin_url: HttpUrl | None = None
    language: Language | None = None
    persona_id: str | None = Field(None, max_length=100, description="Existing interview style")
    voice: Literal["female", "male"] | None = Field(
        None, description="Voice the AI uses when playing this interviewer"
    )

    @field_validator("linkedin_url")
    @classmethod
    def _linkedin_only(cls, v: HttpUrl | None) -> HttpUrl | None:
        if v is not None and not (v.host or "").endswith("linkedin.com"):
            raise ValueError("must be a linkedin.com URL")
        return v


class AskedByIn(_In):
    interviewer_id: str = Field(..., max_length=100)
    date: dt.date | None = None
    note: ShortText = Field(None, description="Where/how it was asked, e.g. 'second round'")

    @field_validator("date")
    @classmethod
    def _not_future(cls, v: dt.date | None) -> dt.date | None:
        if v is not None and v > dt.date.today():
            raise ValueError("must not be in the future")
        return v


class QuestionIn(_In):
    text: QuestionText
    type: QuestionType
    difficulty: int | None = Field(None, ge=1, le=5)
    role_id: str = Field(..., max_length=200)
    project_id: str | None = Field(None, max_length=200)
    asked_in_real_interview: bool = Field(
        False, description="True = the contributor was asked this in a real interview"
    )
    asked_by: AskedByIn | None = None


# ---------- Responses ----------


class EntityRef(BaseModel):
    kind: EntityKind
    id: str = Field(..., description="Company name for companies, id otherwise")
    name: str


class ContributionCreated(BaseModel):
    created: EntityRef


class ContributionConflict(BaseModel):
    """409 body: the item already exists; the client can offer to use it."""

    detail: str
    existing: EntityRef


class IndustryOut(BaseModel):
    name: str


class PersonaOut(BaseModel):
    id: str
    name: str
    style: str | None = None
    tone: str | None = None


# ---------- Bundle: everything from the one-page contribute form ----------


class ResolvedRef(EntityRef):
    created: bool = Field(..., description="False = an existing item was reused")


class _OneOf(_In):
    """Exactly one of `existing*` / `new*` must be set."""

    @model_validator(mode="after")
    def _exactly_one(self):
        values = [v for k, v in self.__dict__.items() if v is not None]
        if len(values) != 1:
            raise ValueError("pick an existing item or describe a new one")
        return self


class CompanyChoice(_OneOf):
    existing: str | None = Field(None, max_length=100, description="Existing company name")
    new: CompanyIn | None = None


class RoleChoice(_OneOf):
    existing_id: str | None = Field(None, max_length=200)
    new: RoleIn | None = None


class ProjectChoice(_OneOf):
    existing_id: str | None = Field(None, max_length=200)
    new: ProjectIn | None = None


class InterviewerChoice(_OneOf):
    existing_id: str | None = Field(None, max_length=100)
    new_name: Name | None = None


MAX_FOLLOW_UPS = 5


class QuestionDraft(_In):
    text: QuestionText
    image_id: str | None = Field(
        None, pattern=r"^[0-9a-f]{32}\.(png|jpg)$", description="From POST /images"
    )
    image_description: Annotated[str | None, Field(max_length=600), AfterValidator(_clean_optional)] = None
    code_snippet: CodeSnippet = Field(None, description="Code shown with the question, kept verbatim")
    code_language: CodeLanguage | None = None
    # Asked right after the main question, in order (e.g. more about the same plot).
    # They only make sense together, so they are stored on the main question.
    follow_ups: list[FollowUpText] = Field(
        default_factory=list, max_length=MAX_FOLLOW_UPS
    )
    merge_into: str | None = Field(
        None,
        max_length=200,
        description="Existing question id this is the same as (decided by the user or the judge)",
    )
    type: QuestionType
    difficulty: int | None = Field(None, ge=1, le=5)
    asked_in_real_interview: bool = False
    # A panel: up to 3 people asked it together. More is almost always a misread
    # list of names (e.g. an email signature), not a real panel.
    interviewers: list[InterviewerChoice] = Field(default_factory=list, max_length=3)
    date: dt.date | None = None
    note: ShortText = None
    # Language the question is written in; questions are never translated.
    language: Language | None = None
    # This contributor's advice on how to answer (kept on their report).
    answer_tip: TipText | None = None

    @field_validator("date")
    @classmethod
    def _not_future(cls, v: dt.date | None) -> dt.date | None:
        if v is not None and v > dt.date.today():
            raise ValueError("must not be in the future")
        return v

    @model_validator(mode="after")
    def _code_with_language(self):
        if (self.code_snippet is None) != (self.code_language is None):
            raise ValueError("code_snippet and code_language must be set together")
        return self


class TipIn(_In):
    """A Good to know entry: shared knowledge about a company or role that is not a question."""

    text: TipText
    kind: TipKind = "preparation"
    language: Language | None = None


MAX_ROLE_GROUPS = 5
MAX_TIPS_PER_SCOPE = 20
MAX_QUESTIONS_PER_SUBMISSION = 50


class RoleGroup(_In):
    """One role of a submission with its questions and Good to know entries."""

    role: RoleChoice
    project: ProjectChoice | None = None
    questions: list[QuestionDraft] = Field(default_factory=list, max_length=MAX_QUESTIONS_PER_SUBMISSION)
    tips: list[TipIn] = Field(default_factory=list, max_length=MAX_TIPS_PER_SCOPE)
    find_on_web: bool = Field(False, description="Also search the web for questions (web research job)")


class BundleIn(_In):
    """Input to POST /contribute: one company and 1-5 roles, saved in one transaction, all or nothing."""

    company: CompanyChoice
    roles: list[RoleGroup] = Field(..., min_length=1, max_length=MAX_ROLE_GROUPS)
    company_tips: list[TipIn] = Field(default_factory=list, max_length=MAX_TIPS_PER_SCOPE)
    # Asked in every role at the company (e.g. "How long have you been at Reply?"): stored once.
    company_questions: list[QuestionDraft] = Field(default_factory=list, max_length=MAX_QUESTIONS_PER_SUBMISSION)
    interview_language: Language | None = Field(
        None, description="Becomes the default language of roles that have none yet; never overwrites"
    )

    @model_validator(mode="after")
    def _has_content(self):
        if sum(len(g.questions) for g in self.roles) + len(self.company_questions) > MAX_QUESTIONS_PER_SUBMISSION:
            raise ValueError(f"at most {MAX_QUESTIONS_PER_SUBMISSION} questions per submission")
        # A new company/role/project is useful on its own: similar roles at other
        # companies lend questions, and its details steer selection. Only a
        # submission that adds nothing at all is rejected.
        adds_something = (
            self.company.new is not None
            or bool(self.company_tips)
            or bool(self.company_questions)
            or any(
                g.role.new is not None
                or (g.project is not None and g.project.new is not None)
                or g.questions
                or g.tips
                or g.find_on_web
                for g in self.roles
            )
        )
        if not adds_something:
            raise ValueError("nothing to save: add questions, Good to know entries, or new details")
        return self


class MergedRef(EntityRef):
    """An incoming question counted as another report of an existing one."""

    submitted_text: str
    times_reported: int


class RoleGroupResult(BaseModel):
    role: ResolvedRef
    project: ResolvedRef | None
    questions_created: list[EntityRef]
    questions_merged: list[MergedRef] = Field(
        ..., description="Same as an existing question: counted as reported again"
    )
    research_job_id: str | None = Field(None, description="Web research started for this role")
    research_note: str | None = Field(None, description="Why web research did not start")


class BundleResult(BaseModel):
    company: ResolvedRef
    roles: list[RoleGroupResult]
    company_questions_created: list[EntityRef] = Field(default_factory=list, description="For all roles")
    company_questions_merged: list[MergedRef] = Field(default_factory=list)
    tips_added: int = 0
    tips_merged: int = Field(0, description="Same as an existing entry: counted as reported again")


# ---------- Extraction from an uploaded file (a draft, never saved directly) ----------


class ExtractedQuestion(BaseModel):
    text: str
    language: Language | None = None
    role_index: int | None = Field(None, description="Index in the draft's roles; None = asked in all roles")
    answer_tip: str | None = None
    type: QuestionType
    asked_in_real_interview: bool
    interviewer_names: list[str] = Field(default_factory=list)
    follow_ups: list[str] = Field(default_factory=list)
    date: dt.date | None = None
    note: str | None = None
    image_id: str | None = Field(None, description="Image from the document this question refers to")
    image_description: str | None = None
    code_snippet: str | None = None
    code_language: CodeLanguage | None = None
    code_indentation_restored: bool = Field(
        False, description="Indentation was lost in the document and rebuilt: ask the user to check"
    )


class TipDraft(BaseModel):
    """A Good to know entry found in the notes; role_index None = for the whole company."""

    text: str
    kind: TipKind
    language: Language | None = None
    role_index: int | None = None


class ExtractTextIn(_In):
    """Pasted interview notes, an email or a question list."""

    text: Annotated[str, Field(min_length=20, max_length=60_000)]


class RoleSuggestion(BaseModel):
    """A role the questions probably belong to; the user picks, nothing is chosen for them."""

    title: str
    reason: str
    existing_role_id: str | None = Field(None, description="Set if the company already has this role")


class DraftRole(BaseModel):
    """A role the notes give questions or facts for, matched against the company's roles."""

    title: str
    seniority: Seniority | None = None
    existing_id: str | None = Field(None, description="Set if the company already has this role")


class ExtractionDraft(BaseModel):
    """What the model found in the file, matched against the graph where possible."""

    company_name: str | None
    company_exists: bool
    # Details for a new company, only when the text states them.
    company_industry: str | None = None
    company_hq: str | None = None
    company_website: str | None = None
    roles: list[DraftRole] = Field(
        default_factory=list, description="Questions and tips point here with role_index"
    )
    role_suggestions: list[RoleSuggestion] = Field(
        default_factory=list,
        description="Only when the document names no role: likely roles from the questions, existing ones first",
    )
    interview_language: Language | None = None
    language_source: Literal["stated", "notes"] = Field(
        "notes", description="stated = the text says so; notes = the language the notes are written in"
    )
    unclear_names: list[str] = Field(
        default_factory=list,
        description="Possibly interviewers, but the text doesn't say (e.g. only in the file name); ask the user",
    )
    questions: list[ExtractedQuestion]
    tips: list[TipDraft] = Field(default_factory=list, description="Good to know entries; role_index None = company")
    truncated: bool = Field(..., description="The file was longer than we read")


# ---------- Duplicate check (before saving) ----------


class Verdict(BaseModel):
    same: bool
    confidence: float = Field(..., ge=0, le=1)
    reason: str


class NameMatch(BaseModel):
    """An existing company/role that is probably the same as the typed name."""

    existing: str = Field(..., description="Company name or role id")
    existing_label: str
    verdict: Verdict


class QuestionMatch(BaseModel):
    """An existing question that may be the same as an incoming one."""

    id: str
    text: str
    source: str | None
    cosine: float
    verdict: Verdict


class CompanyCheckIn(_In):
    name: Name


class RoleCheckIn(_In):
    company: str = Field(..., max_length=100, description="Confirmed existing company")
    title: Name


class QuestionsCheckIn(_In):
    """Exactly one of role_id (questions of a role) or company (questions for all its roles)."""

    role_id: str | None = Field(None, max_length=200, description="Confirmed existing role")
    company: str | None = Field(None, max_length=100, description="Existing company, for questions asked in all roles")
    texts: list[Annotated[str, Field(min_length=10, max_length=1000), AfterValidator(_clean)]] = Field(
        ..., min_length=1, max_length=50
    )
    codes: list[CodeSnippet] | None = Field(
        None, description="Code of each question (same order as texts; null where none)"
    )

    @model_validator(mode="after")
    def _codes_match_texts(self):
        if self.codes is not None and len(self.codes) != len(self.texts):
            raise ValueError("codes must have one entry per text")
        if (self.role_id is None) == (self.company is None):
            raise ValueError("give either role_id or company")
        return self


class NameCheckOut(BaseModel):
    """Nothing is saved. `match` is set if the name is probably an existing item."""

    exact: bool = Field(..., description="Identical (ignoring case/spaces) to an existing item")
    match: NameMatch | None = None


class QuestionsCheckOut(BaseModel):
    """Nothing is saved. Per submitted text (same order): possible duplicates, likeliest first."""

    matches: list[list[QuestionMatch]]


class AvailabilityOut(BaseModel):
    """How many questions an interview for this role could use right now."""

    own: int = Field(..., description="Questions of the role itself (incl. its projects)")
    borrowable: int = Field(..., description="Usable questions from the same job at other companies")
    sources: list[str] = Field(..., description="e.g. 'Data Engineer at Volkswagen'")
    family: str | None = None
