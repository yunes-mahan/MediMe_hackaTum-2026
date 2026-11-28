"""HTTP routes for web research: find interview questions on the internet."""
from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from neo4j import AsyncSession

from app.auth import current_user
from app.graph.driver import get_neo4j_session
from app.graph.repositories import research as repo
from app.schemas.research import ResearchJobOut
from app.schemas.user import UserOut
from app.services.web_research import run_research

router = APIRouter(prefix="/research", tags=["research"])

# Dev stub — later this comes from Entra ID


async def start_research(
    session: AsyncSession, background: BackgroundTasks, role_id: str, user_id: str
) -> str:
    """Start (or join) a research job for a role and schedule it in the background.

    Dev: runs inside the API process. Production needs a queue + worker so a
    restart can't lose jobs (interrupted ones are marked failed on startup).
    """
    try:
        job_id, created = await repo.start_job(session, role_id=role_id, user_id=user_id)
    except repo.RoleNotFound as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Role '{role_id}' not found") from exc
    except repo.ResearchRefused as exc:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, str(exc)) from exc
    if created:  # a joined job is already being worked on
        background.add_task(run_research, job_id, role_id, user_id)
    return job_id


@router.post("/roles/{role_id}", status_code=202, response_model=ResearchJobOut)
async def research_role(
    role_id: str,
    background: BackgroundTasks,
    session: AsyncSession = Depends(get_neo4j_session),
    user: UserOut = Depends(current_user),
) -> ResearchJobOut:
    """Search the web for questions for this role. Returns immediately; poll the job."""
    job_id = await start_research(session, background, role_id, user.id)
    return await get_research_job(job_id, session)


@router.get("/jobs/{job_id}", response_model=ResearchJobOut)
async def get_research_job(
    job_id: str, session: AsyncSession = Depends(get_neo4j_session)
) -> ResearchJobOut:
    job = await repo.get_job(session, job_id)
    if job is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Research job not found")
    if job["status"] == "failed":
        # Internal details stay in the job node and logs.
        job["error"] = "The web search failed. Please try again later."
    job.pop("created_by", None)
    return ResearchJobOut(**job)


@router.post("/jobs/{job_id}/cancel", response_model=ResearchJobOut)
async def cancel_research_job(
    job_id: str, session: AsyncSession = Depends(get_neo4j_session),
    user: UserOut = Depends(current_user),
) -> ResearchJobOut:
    """Stop a running search. Nothing from it is saved; a new search can start right away."""
    if not await repo.cancel_job(session, job_id, user.id):
        job = await repo.get_job(session, job_id)
        if job is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Research job not found")
        # Already finished (or not yours): report its current state unchanged.
    return await get_research_job(job_id, session)
