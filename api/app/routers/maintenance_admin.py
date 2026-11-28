"""Admin → Maintenance: the data cleanup runs and the Graph sign-in certificate."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from azure.core.exceptions import AzureError
from fastapi import APIRouter, Depends
from neo4j import AsyncSession

from app.auth import require
from app.graph.driver import get_neo4j_session
from app.graph.repositories import maintenance as repo
from app.schemas.maintenance import CleanupRunOut, CleanupStatus, GraphCertificateStatus
from app.services import accounts_graph, graph_signin

router = APIRouter(dependencies=[Depends(require("maintenance"))], prefix="/admin/maintenance", tags=["maintenance admin"])

OVERDUE_AFTER = timedelta(hours=48)


@router.get("/cleanup", response_model=CleanupStatus)
async def cleanup_status(session: AsyncSession = Depends(get_neo4j_session)) -> CleanupStatus:
    runs, last_success = await repo.cleanup_runs(session)
    overdue = last_success is None or datetime.now(timezone.utc) - last_success > OVERDUE_AFTER
    return CleanupStatus(runs=[CleanupRunOut(**r) for r in runs], last_success_at=last_success, overdue=overdue)


@router.get("/graph-certificate", response_model=GraphCertificateStatus)
async def graph_certificate_status() -> GraphCertificateStatus:
    """Signs in to Graph (cached token, so usually no Key Vault call) and reports the certificate."""
    try:
        status = await graph_signin.get_signin().check(accounts_graph.SCOPE)
    except graph_signin.SignInNotConfigured as exc:
        return GraphCertificateStatus(ok=False, error=str(exc))
    except AzureError as exc:
        return GraphCertificateStatus(ok=False, error=f"Could not reach Entra or Key Vault ({type(exc).__name__}). Try again later.")
    waiting = status.renewal_waiting
    return GraphCertificateStatus(
        ok=True,
        thumbprint=status.in_use.thumbprint if status.in_use else None,
        expires_on=status.in_use.expires_on if status.in_use else None,
        renewal_waiting=waiting is not None,
        renewal_thumbprint=waiting.thumbprint if waiting else None,
        warning=status.warning,
    )
