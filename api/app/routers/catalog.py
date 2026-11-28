"""HTTP routes for browsing the catalog (companies, roles, projects, interviewers)."""
from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field
from neo4j import AsyncSession

from app.graph.driver import get_neo4j_session
from app.graph.repositories import availability as availability_repo
from app.graph.repositories import good_to_know as good_to_know_repo
from app.graph.repositories import (
    company as company_repo,
    interviewer as interviewer_repo,
    language as language_repo,
    project as project_repo,
    role as role_repo,
    session as session_repo,
)
from app.schemas.catalog import (
    GoodToKnowItem,
    CompanyOut,
    CompanySearchOut,
    InterviewerOut,
    ProjectOut,
    RoleOut,
    RoleQuestionsOut,
)
from app.schemas.language import LanguageDefaultOut
from app.services.azure_openai import get_azure_openai_client
from app.services.question_selection import select_questions, selection_context

router = APIRouter(prefix="/catalog", tags=["catalog"])


@router.get("/companies", response_model=list[CompanyOut])
async def list_companies(
    session: AsyncSession = Depends(get_neo4j_session),
) -> list[CompanyOut]:
    """List every company in the graph."""
    return await company_repo.list_companies(session)


@router.get("/companies/search", response_model=CompanySearchOut)
async def search_companies(
    q: str = Query("", max_length=100, description="Part of a company or industry name"),
    limit: int = Query(30, ge=1, le=100),
    session: AsyncSession = Depends(get_neo4j_session),
) -> CompanySearchOut:
    """Search companies by name or industry; the lists in Practice and Interview use this."""
    companies, has_more = await company_repo.search_companies(session, q, limit)
    return CompanySearchOut(companies=companies, has_more=has_more)


@router.get(
    "/companies/{company_name}/roles",
    response_model=list[RoleOut],
)
async def list_roles(
    company_name: str,
    session: AsyncSession = Depends(get_neo4j_session),
) -> list[RoleOut]:
    """List roles for a given company. Empty for a newly added company."""
    roles = await role_repo.list_roles_by_company(session, company_name)
    if roles is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Company '{company_name}' not found",
        )
    return roles


@router.get(
    "/roles/{role_id}/projects",
    response_model=list[ProjectOut],
)
async def list_projects(
    role_id: str,
    session: AsyncSession = Depends(get_neo4j_session),
) -> list[ProjectOut]:
    """List projects under a given role. May return an empty list."""
    return await project_repo.list_projects_by_role(session, role_id)


@router.get(
    "/roles/{role_id}/interviewers",
    response_model=list[InterviewerOut],
)
async def list_interviewers(
    role_id: str,
    session: AsyncSession = Depends(get_neo4j_session),
) -> list[InterviewerOut]:
    """List interviewers at the company that owns this role."""
    return await interviewer_repo.list_interviewers_by_role(session, role_id)


@router.get(
    "/roles/{role_id}/language",
    response_model=LanguageDefaultOut,
)
async def get_default_language(
    role_id: str,
    project_id: str | None = None,
    interviewer_id: str | None = None,
    session: AsyncSession = Depends(get_neo4j_session),
) -> LanguageDefaultOut:
    """Suggest an interview language from interviewer / project / role / company."""
    resolved = await language_repo.resolve_default_language(
        session,
        role_id=role_id,
        project_id=project_id,
        interviewer_id=interviewer_id,
    )
    if resolved is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Role '{role_id}' not found",
        )
    return resolved



@router.get("/roles/{role_id}/good-to-know", response_model=list[GoodToKnowItem])
async def good_to_know(
    role_id: str, session: AsyncSession = Depends(get_neo4j_session)
) -> list[GoodToKnowItem]:
    """What colleagues shared about the company and this role, most reported first (max 10)."""
    return [GoodToKnowItem(**item) for item in await good_to_know_repo.for_role(session, role_id)]


ALL_LIMIT = 200


@router.get(
    "/roles/{role_id}/questions",
    response_model=RoleQuestionsOut,
)
async def list_role_questions(
    role_id: str,
    project_id: str | None = None,
    interviewer_id: str | None = None,
    limit: int = Query(10, ge=1, le=20),
    all: bool = Query(False, description="Every question of the role to read (up to ALL_LIMIT), none borrowed"),
    session: AsyncSession = Depends(get_neo4j_session),
) -> RoleQuestionsOut:
    """Ranked questions for Practice: the practice set (topped up from similar roles),
    or with all=true every question asked here, to read through. Writes nothing."""
    context = await role_repo.fetch_role_context(
        session, role_id=role_id, project_id=project_id
    )
    if context is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Role '{role_id}' not found",
        )

    interviewer = None
    if interviewer_id:
        interviewer = await session_repo.fetch_interviewer_context(session, interviewer_id)
        if interviewer is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Interviewer '{interviewer_id}' not found",
            )

    if all:
        # The role's own, all its projects' and the company's for all roles; same ranking.
        questions = await session_repo.fetch_session_questions(
            session, role_id=role_id, project_id=None, interviewer_id=interviewer_id,
            limit=ALL_LIMIT, all_projects=True,
        )
    else:
        questions = await session_repo.fetch_questions_with_fallback(
            session,
            role_id=role_id,
            project_id=project_id,
            interviewer_id=interviewer_id,
            limit=limit,
        )
    counts = await availability_repo.for_existing_role(session, role_id)
    return RoleQuestionsOut(
        role_id=role_id,
        role_title=context["role_title"],
        company_name=context["company_name"],
        interviewer=interviewer,
        questions=questions,
        total_own=counts["own"] if counts else None,
    )



class SelectQuestionsIn(BaseModel):
    """What the candidate knows about the job; nothing is saved."""

    model_config = ConfigDict(extra="forbid")

    project_id: str | None = Field(None, max_length=200)
    interviewer_id: str | None = Field(None, max_length=100)
    limit: int = Field(10, ge=1, le=20)
    skills: list[Annotated[str, Field(min_length=1, max_length=60)]] = Field(default_factory=list, max_length=20)
    notes: str | None = Field(None, max_length=3000)


@router.post("/roles/{role_id}/questions/select", response_model=RoleQuestionsOut)
async def select_role_questions(
    role_id: str,
    body: SelectQuestionsIn,
    session: AsyncSession = Depends(get_neo4j_session),
) -> RoleQuestionsOut:
    """Practice list picked for the job details, like an interview. Writes nothing."""
    context = await role_repo.fetch_role_context(session, role_id=role_id, project_id=body.project_id)
    if context is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Role '{role_id}' not found")
    interviewer = None
    if body.interviewer_id:
        interviewer = await session_repo.fetch_interviewer_context(session, body.interviewer_id)
        if interviewer is None:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Interviewer '{body.interviewer_id}' not found")
    questions = await select_questions(
        session,
        get_azure_openai_client(),
        role_id=role_id,
        project_id=body.project_id,
        interviewer_id=body.interviewer_id,
        limit=body.limit,
        context=await selection_context(
            session, role_id, body.project_id, skills=body.skills, notes=(body.notes or "").strip() or None
        ),
    )
    counts = await availability_repo.for_existing_role(session, role_id)
    return RoleQuestionsOut(
        role_id=role_id,
        role_title=context["role_title"],
        company_name=context["company_name"],
        interviewer=interviewer,
        questions=questions,
        total_own=counts["own"] if counts else None,
    )
