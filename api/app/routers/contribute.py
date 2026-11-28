"""HTTP routes for user contributions to the catalog. Changes go live immediately."""
from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import JSONResponse
from neo4j import AsyncSession
from openai import OpenAIError
from pydantic import HttpUrl, TypeAdapter, ValidationError

from app.graph import keys
from app.auth import current_user
from app.graph.driver import get_neo4j_session
from app.graph.repositories import availability as availability_repo
from app.graph.repositories import contribute as repo
from app.graph.repositories import role as role_repo
from app.graph.repositories import similarity
from app.schemas.contribute import (
    DraftRole,
    RoleGroup,
    TipDraft,
    AvailabilityOut,
    BundleIn,
    BundleResult,
    CompanyCheckIn,
    CompanyIn,
    ContributionConflict,
    ContributionCreated,
    EntityRef,
    ExtractedQuestion,
    ExtractionDraft,
    ExtractTextIn,
    IndustryOut,
    InterviewerIn,
    NameCheckOut,
    NameMatch,
    PersonaOut,
    ProjectIn,
    QuestionIn,
    QuestionsCheckIn,
    QuestionsCheckOut,
    RoleCheckIn,
    RoleIn,
    RoleSuggestion,
    Verdict,
)
from app.routers.research import start_research
from app.schemas.user import UserOut
from app.services.azure_openai import get_azure_openai_client
from app.config import get_settings
from app.services.contribution_extract import ContentBlocked, FoundQuestion, extract_contribution, suggest_roles
from app.services.question_images import InvalidImage, clean_image, describe_image, store_image
from app.services.embeddings import embed, question_text_for_embedding
from app.services.resolver import prepare_tips, resolve
from app.services.question_classify import Labels, classify_questions
from app.services.role_family import assign_family
from app.services.document_text import UnsupportedDocument, extract_text
from app.services.project_extract import ProjectDraft, extract_project

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/contribute", tags=["contribute"])

# Dev stub — later this comes from Entra ID

_CONFLICT = {409: {"model": ContributionConflict, "description": "Already exists"}}


async def _created(op: Awaitable[EntityRef]) -> ContributionCreated | JSONResponse:
    """Map repository outcomes to HTTP: 201, 404, 400, or 409 with the existing item."""
    try:
        return ContributionCreated(created=await op)
    except repo.AlreadyExists as exc:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content=ContributionConflict(
                detail=str(exc), existing=exc.existing
            ).model_dump(),
        )
    except repo.NotFound as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except repo.Invalid as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/companies", status_code=201, response_model=ContributionCreated, responses=_CONFLICT)
async def add_company(
    body: CompanyIn,
    session: AsyncSession = Depends(get_neo4j_session),
    user: UserOut = Depends(current_user),
):
    return await _created(repo.create_company(session, body, user.id))


@router.post(
    "/companies/{company_name}/roles",
    status_code=201,
    response_model=ContributionCreated,
    responses=_CONFLICT,
)
async def add_role(
    company_name: str, body: RoleIn, session: AsyncSession = Depends(get_neo4j_session),
    user: UserOut = Depends(current_user),
):
    family = await _family_for(session, body)
    return await _created(repo.create_role(session, company_name, body, user.id, family))


async def _role_title(session: AsyncSession, role_id: str | None) -> str:
    context = await role_repo.fetch_role_context(session, role_id=role_id or "", project_id=None)
    return context["role_title"] if context else ""


async def _labels_for(
    session: AsyncSession, texts: list[str], company: str, role_title: str
) -> list[Labels]:
    """Borrow scope and language per new question. A failure must not block the
    contribution: unlabelled questions are simply not borrowed until m004 labels
    them, and m008 fills in missing languages."""
    try:
        return await classify_questions(
            get_azure_openai_client(), [(t, company, role_title) for t in texts]
        )
    except Exception:
        logger.exception("Could not classify questions")
        return [Labels(None, None)] * len(texts)


async def _scopes_for(
    session: AsyncSession, texts: list[str], company: str, role_title: str
) -> list[str | None]:
    return [labels.borrow_scope for labels in await _labels_for(session, texts, company, role_title)]


async def _family_for(session: AsyncSession, body: RoleIn) -> str | None:
    """Job family for a new role. A failure must not block the contribution:
    the role is saved without one and migration m003 fills it in later."""
    try:
        return await assign_family(
            get_azure_openai_client(),
            title=body.title,
            description=body.description,
            existing_families=await repo.role_families(session),
        )
    except Exception:
        logger.exception("Could not assign a job family to role %r", body.title)
        return None


@router.post(
    "/roles/{role_id}/projects",
    status_code=201,
    response_model=ContributionCreated,
    responses=_CONFLICT,
)
async def add_project(
    role_id: str, body: ProjectIn, session: AsyncSession = Depends(get_neo4j_session),
    user: UserOut = Depends(current_user),
):
    return await _created(repo.create_project(session, role_id, body, user.id))


@router.post(
    "/companies/{company_name}/interviewers",
    status_code=201,
    response_model=ContributionCreated,
    responses=_CONFLICT,
)
async def add_interviewer(
    company_name: str, body: InterviewerIn, session: AsyncSession = Depends(get_neo4j_session),
    user: UserOut = Depends(current_user),
):
    return await _created(repo.create_interviewer(session, company_name, body, user.id))


@router.post("/questions", status_code=201, response_model=ContributionCreated, responses=_CONFLICT)
async def add_question(
    body: QuestionIn,
    session: AsyncSession = Depends(get_neo4j_session),
    user: UserOut = Depends(current_user),
):
    """Low-level single write (exact-text duplicates only); the form uses /check + POST /contribute."""
    [vector] = await embed(get_azure_openai_client(), [body.text])
    context = await role_repo.fetch_role_context(session, role_id=body.role_id, project_id=None) or {}
    [scope] = await _scopes_for(
        session, [body.text], context.get("company_name", ""), context.get("role_title", "")
    )
    return await _created(repo.create_question(session, body, user.id, vector, scope))


# ---------- Pickers for the forms ----------


@router.get("/industries", response_model=list[IndustryOut])
async def list_industries(session: AsyncSession = Depends(get_neo4j_session)):
    return [IndustryOut(name=n) for n in await repo.list_industries(session)]


@router.get("/personas", response_model=list[PersonaOut])
async def list_personas(session: AsyncSession = Depends(get_neo4j_session)):
    return [PersonaOut(**p) for p in await repo.list_personas(session)]


# ---------- One-page contribution: company + role + project + questions ----------


@router.post("", status_code=201, response_model=BundleResult)
async def contribute(
    body: BundleIn,
    background: BackgroundTasks,
    session: AsyncSession = Depends(get_neo4j_session),
    user: UserOut = Depends(current_user),
):
    """Save everything from the contribute form in one transaction (all or nothing).

    Existing company/role/project/interviewers are reused; duplicate questions are
    skipped and reported, never overwritten; Good to know entries that mean the
    same as an existing one are counted again.
    """
    client = get_azure_openai_client()
    company_name = body.company.existing or (body.company.new.name if body.company.new else "")
    existing_roles = {} if body.company.new else {
        keys.normalize(r.title): r.id for r in await role_repo.list_roles_by_company(session, company_name) or []
    }
    try:
        groups = [await _prepare_group(session, client, group, company_name, existing_roles) for group in body.roles]
        company_questions = await _prepare_questions(session, client, body.company_questions, company_name, "all roles")
        company_tips = await prepare_tips(
            session,
            client,
            body.company_tips,
            None if body.company.new else "Company",
            None if body.company.new else keys.normalize(company_name),
        )
    except OpenAIError as exc:
        logger.exception("Embedding or duplicate check failed while saving a contribution")
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Could not save right now. Please try again.") from exc

    try:
        result = await repo.save_bundle(
            session, body, user.id, groups, company_tips,
            repo.PreparedGroup(*company_questions, role_family=None, tips=[]),
        )
    except repo.NotFound as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except repo.Invalid as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    for group, saved in zip(body.roles, result.roles):
        if group.find_on_web:
            # The contribution is already saved; a refused search (cooldown, daily
            # limit) is reported in the result instead of failing the whole request.
            try:
                saved.research_job_id = await start_research(session, background, saved.role.id, user.id)
            except HTTPException as exc:
                saved.research_note = exc.detail
    return result


async def _prepare_questions(
    session: AsyncSession, client, questions: list, company_name: str, role_title: str
) -> tuple[list[list[float] | None], list[str | None]]:
    """Fingerprints and borrow scopes per question (None where merged); fills in missing languages."""
    # Fingerprints for questions that become new nodes (merged ones need none).
    to_embed = [i for i, q in enumerate(questions) if not q.merge_into]
    vectors: list[list[float] | None] = [None] * len(questions)
    texts = [
        question_text_for_embedding(questions[i].text, questions[i].image_description, questions[i].code_snippet)
        for i in to_embed
    ]
    for i, v in zip(to_embed, await embed(client, texts) if texts else []):
        vectors[i] = v
    scopes: list[str | None] = [None] * len(questions)
    if to_embed:
        labels = await _labels_for(session, [questions[i].text for i in to_embed], company_name, role_title)
        for i, label in zip(to_embed, labels):
            scopes[i] = label.borrow_scope
            if questions[i].language is None:
                questions[i].language = label.language
    return vectors, scopes


async def _prepare_group(
    session: AsyncSession,
    client,
    group: RoleGroup,
    company_name: str,
    existing_roles: dict[str, str],
) -> repo.PreparedGroup:
    """Fingerprints, borrow scopes and languages for one role group, before the transaction."""
    role_id = group.role.existing_id or (existing_roles.get(keys.normalize(group.role.new.title)) if group.role.new else None)
    role_title = group.role.new.title if group.role.new else await _role_title(session, group.role.existing_id)
    vectors, scopes = await _prepare_questions(session, client, group.questions, company_name, role_title)
    return repo.PreparedGroup(
        vectors=vectors,
        scopes=scopes,
        role_family=await _family_for(session, group.role.new) if group.role.new else None,
        tips=await prepare_tips(session, client, group.tips, "Role" if role_id else None, role_id),
    )


# ---------- Step-by-step duplicate checks (nothing is saved) ----------
# The form confirms the company first, then the role, then the questions, so each
# check compares against items that are known to exist.


async def _resolve(session: AsyncSession, **kwargs):
    try:
        return await resolve(session, get_azure_openai_client(), **kwargs)
    except (OpenAIError, RuntimeError, ValueError) as exc:
        logger.exception("Duplicate check failed")
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY, "Could not check for duplicates. Please try again."
        ) from exc


@router.post("/check/company", response_model=NameCheckOut)
async def check_company(body: CompanyCheckIn, session: AsyncSession = Depends(get_neo4j_session)):
    """Is this "new" company already in the graph under another name (e.g. BMW Group = BMW)?"""
    if existing := await repo.find_company(session, body.name):
        return NameCheckOut(
            exact=True,
            match=NameMatch(
                existing=existing,
                existing_label=existing,
                verdict=Verdict(same=True, confidence=1.0, reason="Same name"),
            ),
        )
    resolution = await _resolve(
        session, new_company=body.name, company_for_roles=None, new_role_title=None,
        role_id=None, question_texts=[],
    )
    return NameCheckOut(exact=False, match=resolution.company)


@router.post("/check/role", response_model=NameCheckOut)
async def check_role(body: RoleCheckIn, session: AsyncSession = Depends(get_neo4j_session)):
    """Is this "new" role already a role of the company (e.g. MLE = ML Engineer)?"""
    company = await repo.find_company(session, body.company)
    if company is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Company '{body.company}' not found")
    roles = await similarity.role_titles(session, company)
    exact = next((r for r in roles if keys.normalize(r["title"]) == keys.normalize(body.title)), None)
    if exact:
        return NameCheckOut(
            exact=True,
            match=NameMatch(
                existing=exact["id"],
                existing_label=exact["title"],
                verdict=Verdict(same=True, confidence=1.0, reason="Same title"),
            ),
        )
    if not roles:
        return NameCheckOut(exact=False, match=None)
    resolution = await _resolve(
        session, new_company=None, company_for_roles=company, new_role_title=body.title,
        role_id=None, question_texts=[],
    )
    return NameCheckOut(exact=False, match=resolution.role)


@router.post("/check/questions", response_model=QuestionsCheckOut)
async def check_questions(body: QuestionsCheckIn, session: AsyncSession = Depends(get_neo4j_session)):
    """For each text: existing questions of the role (or, for questions asked in all
    roles, of the whole company) that may ask the same thing."""
    resolution = await _resolve(
        session, new_company=None, company_for_roles=None, new_role_title=None,
        role_id=body.role_id,
        questions_company=body.company,
        # The code is part of the question: same words with different code differ.
        question_texts=[
            question_text_for_embedding(text, code=code)
            for text, code in zip(body.texts, body.codes or [None] * len(body.texts), strict=True)
        ],
    )
    return QuestionsCheckOut(matches=resolution.questions)


@router.post("/extract", response_model=ExtractionDraft)
async def extract_from_file(
    file: UploadFile = File(..., description=".pdf, .docx, .pptx, .csv or .txt, up to 10 MB"),
    session: AsyncSession = Depends(get_neo4j_session),
) -> ExtractionDraft:
    """Read a file and propose a contribution. The file is not kept.

    Images that a question refers to (e.g. "the plot below") are stored so the
    draft can show them; nothing else is saved.
    """
    # Read one byte past the limit, so oversized uploads are rejected without
    # loading arbitrarily large bodies into memory.
    data = await file.read(10 * 1024 * 1024 + 1)
    try:
        document = extract_text(
            file.filename or "", data, images=bool(get_settings().assets_blob_endpoint)
        )
    except UnsupportedDocument as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc
    return await _draft_from_text(
        session,
        document.text,
        document.truncated,
        label=file.filename,
        images=document.images,
        file_name=file.filename,
    )


@router.post("/extract-text", response_model=ExtractionDraft)
async def extract_from_text(
    body: ExtractTextIn, session: AsyncSession = Depends(get_neo4j_session)
) -> ExtractionDraft:
    """Same as /extract, for pasted text (notes, an email, a question list). Nothing is saved."""
    return await _draft_from_text(session, body.text, False, label="pasted text")


async def _draft_from_text(
    session: AsyncSession,
    text: str,
    truncated: bool,
    *,
    label: str | None,
    images: list[bytes] | None = None,
    file_name: str | None = None,
) -> ExtractionDraft:
    try:
        found = await extract_contribution(get_azure_openai_client(), text, file_name)
    except ContentBlocked as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc
    except (OpenAIError, ValidationError, ValueError, RuntimeError) as exc:
        logger.exception("Extraction failed for %r", label)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Could not read questions from this text. Please try again.",
        ) from exc

    # Match what the model found against the graph, so the form can preselect it.
    company_name = found.company_name
    existing: list = []
    canonical = await repo.find_company(session, company_name) if company_name else None
    if canonical:
        company_name = canonical
        existing = await role_repo.list_roles_by_company(session, canonical) or []
    by_title = {keys.normalize(r.title): r.id for r in existing}
    roles = [
        DraftRole(
            title=r.title,
            existing_id=by_title.get(keys.normalize(r.title)),
            seniority=None if by_title.get(keys.normalize(r.title)) else r.seniority,
        )
        for r in found.roles
    ]

    # No role in the document: suggestions from the questions, the company's
    # existing roles first. Only a hint: the user picks, nothing is preselected.
    role_suggestions: list[RoleSuggestion] = []
    if not roles and found.questions:
        try:
            suggested = await suggest_roles(
                get_azure_openai_client(), [q.text for q in found.questions], [r.title for r in existing]
            )
        except (OpenAIError, ValueError) as exc:  # a hint must never fail the upload
            logger.warning("Role suggestions failed: %s", exc)
            suggested = []
        role_suggestions = sorted(
            (
                RoleSuggestion(
                    title=r.title, reason=r.reason, existing_role_id=by_title.get(keys.normalize(r.title))
                )
                for r in suggested
            ),
            key=lambda r: r.existing_role_id is None,
        )

    new_company = canonical is None
    return ExtractionDraft(
        company_name=company_name,
        company_exists=not new_company,
        company_industry=await _known_industry(session, found.company_industry) if new_company else None,
        company_hq=_short(found.company_hq) if new_company else None,
        company_website=_website(found.company_website) if new_company else None,
        roles=roles,
        role_suggestions=role_suggestions,
        interview_language=found.interview_language,
        language_source=found.language_source,
        unclear_names=found.unclear_names,
        questions=await _with_images(found.questions, images or []),
        tips=[
            TipDraft(text=i.text, kind=i.kind, language=i.language, role_index=i.role_index)
            for i in found.insights
        ],
        truncated=truncated,
    )


def _short(value: str | None, limit: int = 200) -> str | None:
    value = " ".join((value or "").split())
    return value if 0 < len(value) <= limit else None


def _website(value: str | None) -> str | None:
    """Only a valid http(s) address; the model sometimes returns a bare domain."""
    value = (value or "").strip()
    if value and "://" not in value:
        value = f"https://{value}"
    try:
        return str(_URL.validate_python(value)) if value else None
    except ValidationError:
        return None


_URL = TypeAdapter(HttpUrl)


async def _known_industry(session: AsyncSession, name: str | None) -> str | None:
    """Reuse the existing spelling ("automotive" -> "Automotive"), so industries don't split."""
    name = _short(name, 60)
    if not name:
        return None
    existing = await repo.list_industries(session)
    return next((i for i in existing if i.casefold() == name.casefold()), name)


MIN_IMAGE_SIDE = 120  # px; smaller pictures are logos and icons, not question material


async def _with_images(questions: list[FoundQuestion], images: list[bytes]) -> list[ExtractedQuestion]:
    """Store and describe only the images a question refers to."""
    wanted = sorted({q.image for q in questions if q.image and 1 <= q.image <= len(images)})
    text_for = {q.image: q.text for q in questions if q.image}

    async def prepare(number: int) -> tuple[int, str, str] | None:
        try:
            image = clean_image(images[number - 1])
            if min(image.width, image.height) < MIN_IMAGE_SIDE:
                return None
            image_id, description = await asyncio.gather(
                store_image(image), describe_image(get_azure_openai_client(), image, text_for[number])
            )
            return number, image_id, description
        except InvalidImage:
            return None  # e.g. a Windows metafile; the question is still useful without it
        except Exception:  # noqa: BLE001 - one broken image must not fail the whole draft
            logger.exception("Could not prepare image %d", number)
            return None

    prepared = {r[0]: r[1:] for r in await asyncio.gather(*(prepare(n) for n in wanted)) if r}
    result: list[ExtractedQuestion] = []
    for q in questions:
        out = ExtractedQuestion(**q.model_dump(exclude={"image", "code"}))
        if q.image in prepared:
            out.image_id, out.image_description = prepared[q.image]
        result.append(out)
    return result


# ---------- Project document -> editable project details (nothing is saved) ----------


@router.post("/extract-project", response_model=ProjectDraft)
async def extract_project_from_file(
    file: UploadFile = File(..., description=".pptx, .pdf, .docx or .txt, up to 10 MB"),
) -> ProjectDraft:
    """Read a project presentation/brief and propose name, focus, tech stack and skills."""
    data = await file.read(10 * 1024 * 1024 + 1)
    try:
        document = extract_text(file.filename or "", data)
    except UnsupportedDocument as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    try:
        draft = await extract_project(get_azure_openai_client(), document.text)
    except ContentBlocked as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    except (OpenAIError, ValidationError, ValueError, RuntimeError) as exc:
        logger.exception("Project extraction failed for upload %r", file.filename)
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY, "Could not read this file. Please try again."
        ) from exc
    draft.truncated = document.truncated
    return draft


# ---------- "N questions available" preview ----------


@router.get("/availability", response_model=AvailabilityOut)
async def availability(
    role_id: str | None = Query(None, max_length=200),
    company: str | None = Query(None, max_length=100),
    role_title: str | None = Query(None, max_length=100),
    industry: str | None = Query(None, max_length=60),
    session: AsyncSession = Depends(get_neo4j_session),
) -> AvailabilityOut:
    """For an existing role (role_id), or a role not saved yet (company + role_title)."""
    if role_id:
        result = await availability_repo.for_existing_role(session, role_id)
        if result is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"Role '{role_id}' not found")
        return AvailabilityOut(**result)
    if not (company and role_title):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Give role_id, or company and role_title")
    # A new role: which job family would it join? (Same assignment as on save.)
    family = await _family_for(session, RoleIn(title=role_title))
    if industry is None and (canonical := await repo.find_company(session, company)):
        industry = await _company_industry(session, canonical)
    result = await availability_repo.for_new_role(
        session, family=family, company_name=company, industry=industry
    )
    return AvailabilityOut(**result)


async def _company_industry(session: AsyncSession, company: str) -> str | None:
    record = await (
        await session.run(
            "MATCH (i:Industry)-[:HAS_COMPANY]->(:Company {name: $c}) RETURN i.name AS name", c=company
        )
    ).single()
    return record["name"] if record else None
