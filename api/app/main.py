"""FastAPI application entry point."""
from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from neo4j import AsyncSession
from pydantic import BaseModel

from app.services import ai_key
from app.auth import current_user
from app.config import get_settings
from app.errors import UnexpectedErrorMiddleware
from app.graph.driver import get_neo4j_session, neo4j_driver
from app.routers import accounts as accounts_router
from app.routers import activity as activity_router
from app.routers import ai_key_admin as ai_key_router
from app.routers import auth as auth_router
from app.routers import case_drafts as case_drafts_router
from app.routers import cases as cases_router
from app.routers import cases_admin as cases_admin_router
from app.routers import cases_media as cases_media_router
from app.routers import files as files_router
from app.routers import maintenance_admin as maintenance_admin_router
from app.routers import notifications as notifications_router
from app.routers import patient_session as patient_session_router
from app.routers import patient_share as patient_share_router
from app.routers import practice_history as practice_history_router
from app.routers import realtime as realtime_router
from app.routers import videos as videos_router
from app.services import cleanup

logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Open resources on startup, close on shutdown."""
    settings = get_settings()
    logging.basicConfig(level=settings.log_level)
    if ai_key.missing():
        logger.warning("No OpenAI API key yet: add it under Manage → AI key (or OPENAI_API_KEY in api/.env)")
    await neo4j_driver.connect(settings)
    # Expired conversations: catch up now (in the background) and every 6 hours.
    cleanup_task = asyncio.create_task(cleanup.run_periodically())
    try:
        yield
    finally:
        cleanup_task.cancel()
        await neo4j_driver.close()


settings = get_settings()

app = FastAPI(
    title="Patient Prep API",
    description="Communication training with AI patients",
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


class HealthResponse(BaseModel):
    status: str
    service: str


class ReadyResponse(BaseModel):
    status: str
    neo4j: str


@app.get("/health", response_model=HealthResponse, tags=["system"])
async def health() -> HealthResponse:
    return HealthResponse(status="ok", service="patient-prep-api")


@app.get("/ready", response_model=ReadyResponse, tags=["system"])
async def ready(
    session: AsyncSession = Depends(get_neo4j_session),
) -> ReadyResponse:
    result = await session.run("RETURN 1 AS ok")
    record = await result.single()
    neo4j_ok = "ok" if record and record["ok"] == 1 else "error"
    return ReadyResponse(status="ok", neo4j=neo4j_ok)


# Files: the signed link is the permission (app/routers/files.py).
app.include_router(files_router.router)
# Registration and sign-in: open by nature.
app.include_router(auth_router.router)

# Every router needs a signed-in, active account. Set here, at registration, so a
# new endpoint cannot be forgotten; /health and /ready above stay open for probes.
signed_in = [Depends(current_user)]
for api_router in (
    cases_router.router,
    patient_session_router.router,
    case_drafts_router.router,
    patient_share_router.router,
    realtime_router.router,
    practice_history_router.router,
    notifications_router.router,
    videos_router.router,
):
    app.include_router(api_router, dependencies=signed_in)
app.include_router(accounts_router.me_router, dependencies=signed_in)
# Admin areas: every endpoint declares the permission it needs (read fresh each
# request; tests/test_permissions.py fails if one does not).
for admin_router in (
    cases_admin_router.router,
    cases_media_router.router,
    accounts_router.admin_router,
    maintenance_admin_router.router,
    videos_router.admin_router,
    activity_router.router,
    ai_key_router.router,
):
    app.include_router(admin_router, dependencies=signed_in)