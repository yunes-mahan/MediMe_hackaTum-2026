"""FastAPI application entry point."""
from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from neo4j import AsyncSession
from pydantic import BaseModel

from app.auth import current_user
from app.routers import accounts as accounts_router
from app.routers import history as history_router
from app.routers import knowledge_admin as knowledge_admin_router
from app.routers import maintenance_admin as maintenance_admin_router
from app.routers import notifications as notifications_router
from app.routers import peer_feedback as peer_feedback_router
from app.routers import progress as progress_router
from app.routers import activity as activity_router
from app.routers import videos as videos_router
from app.config import Settings, get_settings
from app.errors import UnexpectedErrorMiddleware
from app.graph.driver import get_neo4j_session, neo4j_driver
from app.graph.repositories import research as research_repo
from app.routers import catalog, contribute as contribute_router, images as images_router, research as research_router, feedback as feedback_router, realtime as realtime_router, session as session_router
from app.services import accounts_graph, history_cleanup, recordings
from app.services.question_images import close_storage
logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Open resources on startup, close on shutdown."""
    settings = get_settings()
    logging.basicConfig(level=settings.log_level)
    if missing := settings.missing_auth_settings():
        # Fail at startup with a clear message instead of rejecting every request later.
        raise RuntimeError(f"Sign-in is not configured: set {', '.join(missing)} (see docs/auth-setup.md)")
    await neo4j_driver.connect(settings)
    # Background research jobs don't survive a restart; don't leave them "running".
    async with neo4j_driver.session(settings.neo4j_database) as session:
        if interrupted := await research_repo.fail_interrupted_jobs(session):
            logger.warning("Marked %d interrupted research job(s) as failed", interrupted)
    # Expired interviews: catch up now (in the background) and every 6 hours.
    cleanup = asyncio.create_task(history_cleanup.run_periodically())
    try:
        yield
    finally:
        cleanup.cancel()
        await neo4j_driver.close()
        await close_storage()
        await accounts_graph.close()
        await recordings.close()


settings = get_settings()

app = FastAPI(
    title="Interview Prep API",
    description="Voice-based interview preparation backend",
    version="0.1.0",
    lifespan=lifespan,
)

# Added first = runs inside CORS, so a crash still carries CORS headers (app/errors.py).
app.add_middleware(UnexpectedErrorMiddleware)

# ---- CORS ----
# Explicit origins only — never use allow_origins=["*"] in production.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(accounts_graph.GraphNotConfigured)
async def graph_not_configured(request: Request, exc: accounts_graph.GraphNotConfigured) -> JSONResponse:
    """Any endpoint that manages accounts: the admin gets a clear message, the log the reason."""
    logger.error("Account service not set up (%s %s): %s", request.method, request.url.path, exc)
    return JSONResponse(status_code=503, content={"detail": "Invitations are not set up correctly. Ask an admin."})


class HealthResponse(BaseModel):
    status: str
    service: str


class ReadyResponse(BaseModel):
    status: str
    neo4j: str


@app.get("/health", response_model=HealthResponse, tags=["system"])
async def health() -> HealthResponse:
    return HealthResponse(status="ok", service="interview-prep-api")


@app.get("/ready", response_model=ReadyResponse, tags=["system"])
async def ready(
    session: AsyncSession = Depends(get_neo4j_session),
) -> ReadyResponse:
    result = await session.run("RETURN 1 AS ok")
    record = await result.single()
    neo4j_ok = "ok" if record and record["ok"] == 1 else "error"
    return ReadyResponse(status="ok", neo4j=neo4j_ok)


# Every router needs a signed-in, active account. Set here, at registration, so a
# new endpoint cannot be forgotten; /health and /ready above stay open for probes.
signed_in = [Depends(current_user)]
for api_router in (
    catalog.router,
    session_router.router,
    feedback_router.router,
    realtime_router.router,
    realtime_router.practice_router,
    contribute_router.router,
    research_router.router,
    images_router.router,
    history_router.router,
    peer_feedback_router.router,
    notifications_router.router,
    progress_router.router,
    videos_router.router,
):
    app.include_router(api_router, dependencies=signed_in)
app.include_router(accounts_router.me_router, dependencies=signed_in)
# Admin areas: every endpoint declares the permission it needs (read fresh each
# request; tests/test_permissions.py fails if one does not).
for admin_router in (
    accounts_router.admin_router,
    knowledge_admin_router.router,
    maintenance_admin_router.router,
    videos_router.admin_router,
    activity_router.router,
):
    app.include_router(admin_router, dependencies=signed_in)