"""Knowledge dashboard: needs Edit or Delete knowledge, for all companies or some.

Lists show only the allowed companies; every change checks the item's company
and is recorded in the activity log."""
from __future__ import annotations

import logging
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from neo4j import AsyncSession
from pydantic import BaseModel, Field

from app.auth import current_user, ensure, require_any
from app.graph.driver import get_neo4j_session
from app.graph.repositories import activity, ownership
from app.graph.repositories import knowledge_admin as repo
from app.schemas.contribute import MAX_FOLLOW_UPS, QuestionSource, QuestionType, TipKind
from app.schemas.knowledge_admin import (
    AdminCompany,
    CompanyEdit,
    InterviewerEdit,
    QuestionEdit,
    RoleEdit,
    TipEdit,
    AdminTip,
    AdminInterviewer,
    AdminQuestion,
    AdminQuestionPage,
    AdminRole,
    KnowledgeGraph,
    KnowledgeOverview,
)
from app.schemas.user import UserOut
from app.services.azure_openai import get_azure_openai_client
from app.services.embeddings import embed, embedding_model, question_text_for_embedding

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/admin/knowledge", tags=["knowledge admin"])

KNOWLEDGE = ("knowledge.edit", "knowledge.delete")
# Reading the dashboard: either knowledge permission, for at least one company.
can_read = require_any(*KNOWLEDGE)


async def _check(session: AsyncSession, user: UserOut, permission: str, kind: ownership.Kind, key: str) -> str | None:
    """The item's company, after checking the person may do this there (404 for a missing item first)."""
    try:
        company = await ownership.company_of(session, kind, key)
    except ownership.NotFound:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"{kind.capitalize()} not found") from None
    ensure(user, permission, company)
    return company


async def _old(session: AsyncSession, label: str, key_prop: str, key: str, fields: list[str]) -> dict:
    """Current values of the fields about to change, for the activity log."""
    if not fields:
        return {}
    props = ", ".join(f".{f}" for f in fields)  # field names come from our own schemas
    record = await (
        await session.run(f"MATCH (n:{label} {{{key_prop}: $key}}) RETURN n {{{props}}} AS props", key=key)
    ).single()
    return dict(record["props"]) if record else {}


def _diff(old: dict, new: dict) -> dict:
    return {k: [old.get(k), v] for k, v in new.items() if old.get(k) != v}


@router.get("/overview", response_model=KnowledgeOverview)
async def overview(
    session: AsyncSession = Depends(get_neo4j_session), user: UserOut = Depends(can_read)
) -> KnowledgeOverview:
    return KnowledgeOverview(**await repo.overview(session, user.companies(*KNOWLEDGE)))


@router.get("/questions", response_model=AdminQuestionPage)
async def questions(
    industry: str | None = None,
    company: str | None = None,
    role_id: str | None = None,
    type: QuestionType | None = None,
    source: QuestionSource | None = None,
    has_image: bool | None = None,
    has_code: bool | None = None,
    search: str | None = Query(None, max_length=200),
    page: int = Query(1, ge=1),
    session: AsyncSession = Depends(get_neo4j_session),
    user: UserOut = Depends(can_read),
) -> AdminQuestionPage:
    items, total = await repo.list_questions(
        session, industry=industry, company=company, role_id=role_id, type=type, source=source,
        has_image=has_image, has_code=has_code, search=search, page=page, allowed=user.companies(*KNOWLEDGE),
    )
    return AdminQuestionPage(
        items=[AdminQuestion(**i) for i in items], total=total, page=page, page_size=repo.PAGE_SIZE
    )


@router.get("/companies", response_model=list[AdminCompany])
async def companies(
    session: AsyncSession = Depends(get_neo4j_session), user: UserOut = Depends(can_read)
) -> list[AdminCompany]:
    return [AdminCompany(**c) for c in await repo.list_companies(session, user.companies(*KNOWLEDGE))]


@router.get("/roles", response_model=list[AdminRole])
async def roles(
    session: AsyncSession = Depends(get_neo4j_session), user: UserOut = Depends(can_read)
) -> list[AdminRole]:
    return [AdminRole(**r) for r in await repo.list_roles(session, user.companies(*KNOWLEDGE))]


@router.get("/interviewers", response_model=list[AdminInterviewer])
async def interviewers(
    session: AsyncSession = Depends(get_neo4j_session), user: UserOut = Depends(can_read)
) -> list[AdminInterviewer]:
    return [AdminInterviewer(**i) for i in await repo.list_interviewers(session, user.companies(*KNOWLEDGE))]


@router.get("/graph", response_model=KnowledgeGraph)
async def graph(
    company: str | None = None,
    industry: str | None = None,
    session: AsyncSession = Depends(get_neo4j_session),
    user: UserOut = Depends(can_read),
) -> KnowledgeGraph:
    if bool(company) == bool(industry):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Choose either a company or an industry")
    return KnowledgeGraph(
        **await repo.graph(session, company=company, industry=industry, allowed=user.companies(*KNOWLEDGE))
    )


# ---------- Fixing entries ----------

def _errors(exc: Exception) -> HTTPException:
    if isinstance(exc, repo.NotFound):
        return HTTPException(status.HTTP_404_NOT_FOUND, f"{exc} not found")
    return HTTPException(status.HTTP_409_CONFLICT, str(exc))


@router.patch("/questions/{question_id}", status_code=204)
async def edit_question(
    question_id: str,
    body: QuestionEdit,
    session: AsyncSession = Depends(get_neo4j_session),
    admin: UserOut = Depends(current_user),
) -> None:
    company = await _check(session, admin, "knowledge.edit", "question", question_id)
    changes = body.model_dump(exclude_unset=True, exclude_none=True)
    if not changes:
        return
    current = await repo.get_question_for_edit(session, question_id)
    if current is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Question not found")
    old = await _old(session, "Question", "id", question_id, list(changes))
    embedding = None
    if "text" in changes and changes["text"] != current["text"]:
        # The fingerprint must describe the corrected question (with its image and code).
        [embedding] = await embed(
            get_azure_openai_client(),
            [question_text_for_embedding(changes["text"], current["image_description"], current["code_snippet"])],
        )
    await session.execute_write(
        lambda tx: repo.update_question(
            tx, question_id, changes, admin.id, embedding, embedding_model() if embedding else None
        )
    )
    await activity.record(
        session, actor_id=admin.id, action="question.edit", item_kind="question", item_id=question_id,
        item_label=changes.get("text", current["text"]), company=company, changes=_diff(old, changes),
    )


@router.patch("/companies/{name}", response_model=dict)
async def edit_company(
    name: str,
    body: CompanyEdit,
    session: AsyncSession = Depends(get_neo4j_session),
    admin: UserOut = Depends(current_user),
) -> dict:
    await _check(session, admin, "knowledge.edit", "company", name)
    changes = body.model_dump(exclude_unset=True)
    if "website" in changes and changes["website"] is not None:
        changes["website"] = str(changes["website"])
    old = await _old(session, "Company", "name", name, [k for k in changes if k != "industry"])
    try:
        new_name = await session.execute_write(lambda tx: repo.update_company(tx, name, changes, admin.id))
    except (repo.NotFound, repo.Conflict) as exc:
        raise _errors(exc) from exc
    await activity.record(
        session, actor_id=admin.id, action="company.edit", item_kind="company", item_id=new_name,
        item_label=new_name, company=new_name, changes=_diff(old, changes),
    )
    return {"name": new_name}


@router.patch("/roles/{role_id}", status_code=204)
async def edit_role(
    role_id: str,
    body: RoleEdit,
    session: AsyncSession = Depends(get_neo4j_session),
    admin: UserOut = Depends(current_user),
) -> None:
    company = await _check(session, admin, "knowledge.edit", "role", role_id)
    changes = body.model_dump(exclude_unset=True)
    old = await _old(session, "Role", "id", role_id, list(changes))
    try:
        await session.execute_write(lambda tx: repo.update_role(tx, role_id, changes, admin.id))
    except repo.NotFound as exc:
        raise _errors(exc) from exc
    await activity.record(
        session, actor_id=admin.id, action="role.edit", item_kind="role", item_id=role_id,
        item_label=changes.get("title") or old.get("title"), company=company, changes=_diff(old, changes),
    )


@router.patch("/interviewers/{interviewer_id}", status_code=204)
async def edit_interviewer(
    interviewer_id: str,
    body: InterviewerEdit,
    session: AsyncSession = Depends(get_neo4j_session),
    admin: UserOut = Depends(current_user),
) -> None:
    company = await _check(session, admin, "knowledge.edit", "interviewer", interviewer_id)
    changes = body.model_dump(exclude_unset=True)
    old = await _old(session, "Interviewer", "id", interviewer_id, list(changes))
    try:
        await session.execute_write(lambda tx: repo.update_interviewer(tx, interviewer_id, changes, admin.id))
    except repo.NotFound as exc:
        raise _errors(exc) from exc
    await activity.record(
        session, actor_id=admin.id, action="interviewer.edit", item_kind="interviewer", item_id=interviewer_id,
        item_label=changes.get("name") or old.get("name"), company=company, changes=_diff(old, changes),
    )


async def _delete(session: AsyncSession, admin: UserOut, kind: ownership.Kind, key: str, fn) -> None:
    company = await _check(session, admin, "knowledge.delete", kind, key)
    try:
        label = await session.execute_write(lambda tx: fn(tx, key))
    except (repo.NotFound, repo.Conflict) as exc:
        raise _errors(exc) from exc
    # Deletions are final: the activity log keeps who removed what.
    logger.info("%s deleted %s %s (%s)", admin.id, kind, key, label)
    await activity.record(
        session, actor_id=admin.id, action=f"{kind}.delete", item_kind=kind, item_id=key,
        item_label=label, company=company,
    )


@router.delete("/questions/{question_id}", status_code=204)
async def delete_question(
    question_id: str, session: AsyncSession = Depends(get_neo4j_session), admin: UserOut = Depends(current_user)
) -> None:
    await _delete(session, admin, "question", question_id, repo.delete_question)


@router.delete("/interviewers/{interviewer_id}", status_code=204)
async def delete_interviewer(
    interviewer_id: str, session: AsyncSession = Depends(get_neo4j_session), admin: UserOut = Depends(current_user)
) -> None:
    await _delete(session, admin, "interviewer", interviewer_id, repo.delete_interviewer)


@router.delete("/roles/{role_id}", status_code=204)
async def delete_role(
    role_id: str, session: AsyncSession = Depends(get_neo4j_session), admin: UserOut = Depends(current_user)
) -> None:
    await _delete(session, admin, "role", role_id, repo.delete_role)


@router.delete("/companies/{name}", status_code=204)
async def delete_company(
    name: str, session: AsyncSession = Depends(get_neo4j_session), admin: UserOut = Depends(current_user)
) -> None:
    await _delete(session, admin, "company", name, repo.delete_company)


# ---------- Grouping questions ----------


class FollowUpOf(BaseModel):
    main_id: str = Field(..., max_length=200)


@router.post("/questions/{question_id}/follow-up-of", status_code=204)
async def make_follow_up(
    question_id: str,
    body: FollowUpOf,
    session: AsyncSession = Depends(get_neo4j_session),
    admin: UserOut = Depends(current_user),
) -> None:
    """Ask this question as a follow-up of another one; it is hidden but kept for history."""
    company = await _check(session, admin, "knowledge.edit", "question", question_id)
    # The main question must be one the person may edit too.
    await _check(session, admin, "knowledge.edit", "question", body.main_id)
    try:
        await session.execute_write(
            lambda tx: repo.make_follow_up(tx, question_id, body.main_id, admin.id, MAX_FOLLOW_UPS)
        )
    except (repo.NotFound, repo.Conflict) as exc:
        raise _errors(exc) from exc
    await activity.record(
        session, actor_id=admin.id, action="question.follow_up", item_kind="question", item_id=question_id,
        company=company, changes={"follow_up_of": body.main_id},
        item_label=(await _old(session, "Question", "id", question_id, ["text"])).get("text"),
    )


@router.post("/questions/{question_id}/all-roles", status_code=204)
async def use_for_all_roles(
    question_id: str, session: AsyncSession = Depends(get_neo4j_session), admin: UserOut = Depends(current_user)
) -> None:
    """Asked in every role of its company from now on."""
    company = await _check(session, admin, "knowledge.edit", "question", question_id)
    try:
        await session.execute_write(lambda tx: repo.use_for_all_roles(tx, question_id, admin.id))
    except repo.NotFound as exc:
        raise _errors(exc) from exc
    await activity.record(
        session, actor_id=admin.id, action="question.all_roles", item_kind="question", item_id=question_id,
        company=company, item_label=(await _old(session, "Question", "id", question_id, ["text"])).get("text"),
    )


# ---------- Good to know ----------


@router.get("/good-to-know", response_model=list[AdminTip])
async def good_to_know(
    company: str | None = Query(None, max_length=100),
    kind: TipKind | None = None,
    session: AsyncSession = Depends(get_neo4j_session),
    user: UserOut = Depends(can_read),
) -> list[AdminTip]:
    return [AdminTip(**row) for row in await repo.list_tips(session, company, kind, user.companies(*KNOWLEDGE))]


@router.patch("/good-to-know/{tip_id}", status_code=204)
async def edit_tip(
    tip_id: str,
    body: TipEdit,
    session: AsyncSession = Depends(get_neo4j_session),
    admin: UserOut = Depends(current_user),
) -> None:
    company = await _check(session, admin, "knowledge.edit", "tip", tip_id)
    changes = body.model_dump(exclude_unset=True, exclude_none=True)
    if not changes:
        return
    old = await _old(session, "Tip", "id", tip_id, list(changes))
    current = await repo.get_tip_text(session, tip_id)
    if current is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Good to know entry not found")
    embedding = None
    if "text" in changes and changes["text"] != current:
        # Duplicate detection compares against the corrected text.
        [embedding] = await embed(get_azure_openai_client(), [changes["text"]])
    try:
        await session.execute_write(
            lambda tx: repo.update_tip(tx, tip_id, changes, admin.id, embedding, embedding_model() if embedding else None)
        )
    except repo.NotFound as exc:
        raise _errors(exc) from exc
    await activity.record(
        session, actor_id=admin.id, action="tip.edit", item_kind="tip", item_id=tip_id,
        item_label=changes.get("text", current), company=company, changes=_diff(old, changes),
    )


@router.delete("/good-to-know/{tip_id}", status_code=204)
async def delete_tip(
    tip_id: str, session: AsyncSession = Depends(get_neo4j_session), admin: UserOut = Depends(current_user)
) -> None:
    await _delete(session, admin, "tip", tip_id, repo.delete_tip)
