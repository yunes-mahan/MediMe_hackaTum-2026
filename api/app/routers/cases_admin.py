"""Admin: patient cases with everything (facts, solution, checklist) and how each is simulated."""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from neo4j import AsyncSession
from pydantic import BaseModel

from app.auth import current_user, require
from app.graph.driver import get_neo4j_session
from app.graph.repositories import activity
from app.graph.repositories import graph_view
from app.graph.repositories import patient_case as repo
from app.schemas.patient_case import CaseFull, CaseSeed, CaseSummary, PatientPersona, SimulationSettings
from app.schemas.user import UserOut
from app.services import case_media
from app.services.patient_prompt import build_patient_prompt

PERMISSION = "knowledge.edit"
router = APIRouter(prefix="/admin/cases", tags=["cases admin"], dependencies=[Depends(require(PERMISSION))])


class StatusIn(BaseModel):
    status: Literal["published", "draft"]


class CaseMeta(BaseModel):
    status: Literal["published", "draft"]
    source: str
    verified: bool
    source_urls: list[str]


class PromptPreview(BaseModel):
    language: str
    prompt: str


def _not_found() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, "Case not found")


@router.get("", response_model=list[CaseSummary])
async def list_all(session: AsyncSession = Depends(get_neo4j_session)) -> list[CaseSummary]:
    """Drafts included."""
    return await repo.list_cases(session, include_drafts=True)


class GraphNode(BaseModel):
    id: str
    kind: str
    label: str
    detail: str | None = None
    case_id: str | None = None


class GraphEdge(BaseModel):
    source: str
    target: str
    label: str


class CaseGraph(BaseModel):
    nodes: list[GraphNode]
    edges: list[GraphEdge]


@router.get("/graph", response_model=CaseGraph)
async def graph(case_id: str | None = None, session: AsyncSession = Depends(get_neo4j_session)) -> CaseGraph:
    """All patients with specialties and conversation types, or one patient with everything it is made of."""
    data = await graph_view.case_graph(session, case_id) if case_id else await graph_view.overview(session)
    if data is None:
        raise _not_found()
    return CaseGraph(**data)


@router.get("/{case_id}", response_model=CaseFull)
async def get_case(case_id: str, session: AsyncSession = Depends(get_neo4j_session)) -> CaseFull:
    found = await repo.get_full(session, case_id)
    if found is None:
        raise _not_found()
    return found


@router.get("/{case_id}/prompt", response_model=PromptPreview)
async def preview_prompt(
    case_id: str, language: Literal["de", "en"] | None = None, session: AsyncSession = Depends(get_neo4j_session)
) -> PromptPreview:
    """The patient prompt the voice model gets (never contains the solution)."""
    found = await repo.get_full(session, case_id)
    if found is None:
        raise _not_found()
    lang = language or found.language
    return PromptPreview(language=lang, prompt=build_patient_prompt(found, session_language=lang))


@router.put("/{case_id}/simulation", response_model=CaseFull)
async def set_simulation(
    case_id: str,
    body: SimulationSettings,
    session: AsyncSession = Depends(get_neo4j_session),
    admin: UserOut = Depends(current_user),
) -> CaseFull:
    before = await repo.get_full(session, case_id)
    if before is None or not await repo.set_simulation(session, case_id, body):
        raise _not_found()
    await activity.record(session, actor_id=admin.id, action="case.simulation", item_kind="case", item_id=case_id,
                          item_label=before.title,
                          changes={"before": before.simulation.model_dump(), "after": body.model_dump()})
    return await repo.get_full(session, case_id)  # type: ignore[return-value]


@router.put("/{case_id}/status", response_model=CaseFull)
async def set_status(
    case_id: str,
    body: StatusIn,
    session: AsyncSession = Depends(get_neo4j_session),
    admin: UserOut = Depends(current_user),
) -> CaseFull:
    before = await repo.get_full(session, case_id)
    if before is None or not await repo.set_status(session, case_id, body.status):
        raise _not_found()
    await activity.record(session, actor_id=admin.id, action="case.publish" if body.status == "published" else "case.unpublish", item_kind="case",
                          item_id=case_id, item_label=before.title)
    return await repo.get_full(session, case_id)  # type: ignore[return-value]


@router.get("/{case_id}/meta", response_model=CaseMeta)
async def meta(case_id: str, session: AsyncSession = Depends(get_neo4j_session)) -> CaseMeta:
    found = await repo.case_meta(session, case_id)
    if found is None:
        raise _not_found()
    return CaseMeta(**{k: found[k] for k in ("status", "source", "verified", "source_urls")})


@router.get("/{case_id}/seed", response_model=CaseSeed)
async def get_seed(case_id: str, session: AsyncSession = Depends(get_neo4j_session)) -> CaseSeed:
    """The whole case as JSON, for editing."""
    found = await repo.get_seed(session, case_id)
    if found is None:
        raise _not_found()
    return found


@router.put("/{case_id}/seed", response_model=CaseFull)
async def put_seed(
    case_id: str,
    body: CaseSeed,
    session: AsyncSession = Depends(get_neo4j_session),
    admin: UserOut = Depends(current_user),
) -> CaseFull:
    """Replace the case content; status, source and links stay. Seed cases get a higher
    seed version so a restart does not overwrite the edit with the seed file."""
    current = await repo.case_meta(session, case_id)
    if current is None:
        raise _not_found()
    if body.id != case_id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "The id cannot be changed")
    known_specialties = {s.key for s in await repo.list_specialties(session)}
    known_tasks = {t.key for t in await repo.list_tasks(session)}
    if body.specialty not in known_specialties or not set(body.tasks) <= known_tasks:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Unknown specialty or communication task")
    body = body.model_copy(update={"seed_version": max(body.seed_version, current["seed_version"]) + 100})
    await repo.upsert_case(
        session, body, force=True, status=current["status"], source=current["source"],
        verified=current["verified"], source_urls=current["source_urls"],
    )
    for name in await repo.drop_orphan_scans(session, case_id, [r.id for r in body.records]):
        await case_media.delete(name)
    await activity.record(session, actor_id=admin.id, action="case.edit", item_kind="case", item_id=case_id,
                          item_label=body.title)
    return await repo.get_full(session, case_id)  # type: ignore[return-value]


@router.put("/{case_id}/persona", response_model=CaseFull)
async def set_persona(
    case_id: str, body: PatientPersona, session: AsyncSession = Depends(get_neo4j_session),
    admin: UserOut = Depends(current_user),
) -> CaseFull:
    """Who the patient is and how they sound (mood, accent, grammar, fillers, talkativeness)."""
    before = await repo.get_full(session, case_id)
    if before is None or not await repo.set_persona(session, case_id, body):
        raise _not_found()
    changes = {k: [getattr(before.patient, k), v] for k, v in body.model_dump().items() if getattr(before.patient, k) != v}
    await activity.record(session, actor_id=admin.id, action="case.persona", item_kind="case", item_id=case_id,
                          item_label=before.title, changes=changes or None)
    return await repo.get_full(session, case_id)  # type: ignore[return-value]


@router.delete("/{case_id}", status_code=204, dependencies=[Depends(require("knowledge.delete"))])
async def delete(
    case_id: str, session: AsyncSession = Depends(get_neo4j_session), admin: UserOut = Depends(current_user)
) -> None:
    before = await repo.get_full(session, case_id)
    files = await repo.delete_case(session, case_id) if before else None
    if files is None:
        raise _not_found()
    for name in files:
        await case_media.delete(name)
    await activity.record(session, actor_id=admin.id, action="case.delete", item_kind="case", item_id=case_id,
                          item_label=before.title)
