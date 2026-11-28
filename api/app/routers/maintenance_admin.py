"""Admin → Maintenance: the data cleanup runs."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from neo4j import AsyncSession

from app.auth import require
from app.graph.driver import get_neo4j_session
from app.graph.repositories import maintenance as repo
from app.schemas.maintenance import CleanupRunOut, CleanupStatus

router = APIRouter(dependencies=[Depends(require("maintenance"))], prefix="/admin/maintenance", tags=["maintenance admin"])

OVERDUE_AFTER = timedelta(hours=48)


@router.get("/cleanup", response_model=CleanupStatus)
async def cleanup_status(session: AsyncSession = Depends(get_neo4j_session)) -> CleanupStatus:
    runs, last_success = await repo.cleanup_runs(session)
    overdue = last_success is None or datetime.now(timezone.utc) - last_success > OVERDUE_AFTER
    return CleanupStatus(runs=[CleanupRunOut(**r) for r in runs], last_success_at=last_success, overdue=overdue)

