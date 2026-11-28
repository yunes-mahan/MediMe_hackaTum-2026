"""HTTP routes for practice interview sessions."""
from __future__ import annotations

import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from neo4j import AsyncSession
from openai import OpenAIError
from pydantic import TypeAdapter, ValidationError

from app.auth import current_user
from app.graph.driver import get_neo4j_session
from app.graph.repositories import language as language_repo
from app.graph.repositories import contribute as contribute_repo
from app.graph.repositories import good_to_know as good_to_know_repo
from app.graph.repositories import role as role_repo
from app.graph.repositories import session as session_repo
from app.schemas.language import Language, LanguageSource
from app.schemas.contribute import ProjectIn
from app.schemas.good_to_know import GoodToKnowItem
from app.services.question_translate import translate_questions
from app.schemas.interview_feedback import InterviewFeedbackResponse
from app.schemas.session import (
    InterviewerContext,
    InterviewerDisplay,
    SessionEndRequest,
    SessionInfo,
    SessionEndResponse,
    SessionStartRequest,
    SessionStartResponse,
    TranscriptLineIn,
)
from app.schemas.user import UserOut
from app.services.azure_openai import get_azure_openai_client
from app.services.interviewer_identity import choose_identity
from app.services.question_selection import select_questions, selection_context
from app.services.interview_feedback import (
    NothingToGradeError,
    generate_interview_feedback,
    interview_feedback_deployment,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/session", tags=["session"])


# Dev stub — later this comes from Entra ID


@router.post("/start", response_model=SessionStartResponse)
async def start_session(
    body: SessionStartRequest,
    session: AsyncSession = Depends(get_neo4j_session),
    user: UserOut = Depends(current_user),
) -> SessionStartResponse:
    """Create a session and return the ranked questions + interviewer context."""
    # 1. Pull interviewer context first (if any). If an id was given but not found, 400.
    interviewer: InterviewerContext | None = None
    if body.interviewer_id:
        interviewer = await session_repo.fetch_interviewer_context(
            session, body.interviewer_id
        )
        if interviewer is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Interviewer '{body.interviewer_id}' not found",
            )

    # 2. Optionally share what the candidate entered with colleagues.
    project_id = body.project_id
    if body.save_as_project:
        details = body.save_as_project
        try:
            project_id = (
                await contribute_repo.create_project(
                    session,
                    body.role_id,
                    ProjectIn(
                        name=details.name,
                        # Never fall back to the candidate's notes: the UI promises they stay private.
                        focus=details.focus,
                        tech_stack=details.tech_stack,
                    ),
                    user.id,
                )
            ).id
        except contribute_repo.AlreadyExists as exc:
            project_id = exc.existing.id  # same name exists: use it
        except contribute_repo.NotFound as exc:
            raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    if body.save_skills_to_role:
        await role_repo.add_role_skills(session, body.role_id, body.skills_to_share, user.id)

    # 3. Questions: ranked, or picked for what we know about the job if anything.
    context = await selection_context(
        session, body.role_id, project_id, skills=body.skills, notes=body.project_context
    )
    questions = await select_questions(
        session,
        get_azure_openai_client(),
        role_id=body.role_id,
        project_id=project_id,
        interviewer_id=body.interviewer_id,
        limit=body.question_limit,
        context=context,
        minutes=body.duration_minutes,
    )
    if not questions:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No questions found for role '{body.role_id}'",
        )

    # 4. Language: the user's pick wins, otherwise resolve from the graph.
    language: Language
    language_source: LanguageSource
    if body.language:
        language, language_source = body.language, "user"
    else:
        resolved = await language_repo.resolve_default_language(
            session,
            role_id=body.role_id,
            project_id=project_id,
            interviewer_id=body.interviewer_id,
        )
        if resolved is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Role '{body.role_id}' not found",
            )
        language, language_source = resolved.language, resolved.source

    # 5. Who the candidate sees and hears (fixed for the whole session).
    identity = choose_identity(language, interviewer)

    # 6. Questions in the interview language, so the voice reads them instead of
    # translating while speaking (which keeps an English accent). Never fails.
    asked = await translate_questions(get_azure_openai_client(), questions, language)

    # 7. Create the Session node, linked to role/project/interviewer.
    session_id, created_at = await session_repo.create_session(
        session,
        user_id=user.id,
        role_id=body.role_id,
        project_id=project_id,
        interviewer_id=body.interviewer_id,
        language=language,
        question_ids=[q.id for q in questions],
        identity=identity,
        project_context=body.project_context,
        skills=body.skills,
        duration_minutes=body.duration_minutes,
        retention_days=user.retention_days,
        asked=asked,
    )

    return SessionStartResponse(
        session_id=session_id,
        created_at=created_at,
        role_id=body.role_id,
        project_id=project_id,
        language=language,
        language_source=language_source,
        interviewer=interviewer,
        interviewer_display=InterviewerDisplay(
            name=identity.name, title=identity.title, voice_gender=identity.voice_gender
        ),
        questions=questions,
    )


@router.post("/{session_id}/end", response_model=SessionEndResponse)
async def end_session(
    session_id: str,
    body: SessionEndRequest,
    session: AsyncSession = Depends(get_neo4j_session),
    user: UserOut = Depends(current_user),
) -> SessionEndResponse:
    """Save the transcript when a live interview ends. Safe to call more than once."""
    saved = await session_repo.end_session(
        session, session_id=session_id, user_id=user.id, body=body
    )
    if saved is None:
        # Same response for "doesn't exist" and "not yours", so ids can't be probed.
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Session '{session_id}' not found",
        )
    return SessionEndResponse(session_id=session_id, **saved)


def _session_not_found(session_id: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Session '{session_id}' not found",
    )


@router.get("/{session_id}/feedback", response_model=InterviewFeedbackResponse)
async def get_interview_feedback(
    session_id: str,
    session: AsyncSession = Depends(get_neo4j_session),
    user: UserOut = Depends(current_user),
) -> InterviewFeedbackResponse:
    """Return saved feedback, or 404 if none has been generated yet."""
    stored = await session_repo.load_for_feedback(
        session, session_id=session_id, user_id=user.id
    )
    if stored is None or stored["feedback_json"] is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No feedback for this session yet",
        )
    return await _with_question_details(session, session_id, stored["feedback_json"])


@router.post("/{session_id}/feedback", response_model=InterviewFeedbackResponse)
async def create_interview_feedback(
    session_id: str,
    session: AsyncSession = Depends(get_neo4j_session),
    user: UserOut = Depends(current_user),
) -> InterviewFeedbackResponse:
    """Grade the saved transcript once; later calls return the stored feedback."""
    stored = await session_repo.load_for_feedback(
        session, session_id=session_id, user_id=user.id
    )
    if stored is None:
        raise _session_not_found(session_id)
    if stored["feedback_json"] is not None:
        return await _with_question_details(session, session_id, stored["feedback_json"])
    if stored["transcript_json"] is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The interview has not been saved yet. End the interview first.",
        )

    context = await session_repo.load_session_context(session, session_id)
    if context is None:
        raise _session_not_found(session_id)

    lines = TypeAdapter(list[TranscriptLineIn]).validate_json(stored["transcript_json"])
    try:
        feedback, metrics = await generate_interview_feedback(
            get_azure_openai_client(),
            lines=lines,
            language=context["language"],
            company_name=context["company_name"],
            role_title=context["role_title"],
            questions=context["questions"],
            project_context="\n".join(
                p
                for p in (
                    context["project_context"],
                    f"Skills the job needs: {', '.join(context['skills'])}" if context["skills"] else None,
                )
                if p
            )
            or None,
            company_values=await good_to_know_repo.company_values(session, context["role_id"]),
            answer_tips=await good_to_know_repo.answer_tips(session, [q.id for q in context["questions"]]),
        )
    except NothingToGradeError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
    except (OpenAIError, ValidationError, ValueError, RuntimeError) as exc:
        logger.exception("Interview feedback generation failed for %s", session_id)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Feedback could not be generated. Please try again.",
        ) from exc

    response = InterviewFeedbackResponse(
        session_id=session_id,
        generated_at=datetime.now(timezone.utc),
        model=interview_feedback_deployment(),
        language=context["language"],
        metrics=metrics,
        feedback=feedback,
    )
    saved_json = await session_repo.save_feedback(
        session,
        session_id=session_id,
        user_id=user.id,
        feedback_json=response.model_dump_json(),
        scores=[
            {
                "question_id": q.question_id,
                "asked": q.asked,
                "relevance": q.relevance,
                "quality": q.quality,
            }
            for q in feedback.questions
        ],
    )
    if saved_json is None:
        raise _session_not_found(session_id)
    # If a concurrent request saved first, return that one so every caller sees the same result.
    return await _with_question_details(session, session_id, saved_json)


async def _with_question_details(
    session: AsyncSession, session_id: str, feedback_json: str
) -> InterviewFeedbackResponse:
    """Add each question's image and follow-ups, so they can be reviewed with the feedback."""
    response = InterviewFeedbackResponse.model_validate_json(feedback_json)
    by_id = {q.id: q for q in await session_repo.fetch_questions_for_session(session, session_id)}
    for qf in response.feedback.questions:
        if q := by_id.get(qf.question_id):
            qf.image_id, qf.image_description, qf.follow_ups = q.image_id, q.image_description, q.follow_ups
            qf.code_snippet, qf.code_language = q.code_snippet, q.code_language
            qf.original_text = q.original_text
    return response



@router.get("/{session_id}", response_model=SessionInfo)
async def get_session_info(
    session_id: str, session: AsyncSession = Depends(get_neo4j_session),
    user: UserOut = Depends(current_user),
) -> SessionInfo:
    """What the pre-join screen shows: company, role, language, interviewer."""
    if await session_repo.load_for_feedback(session, session_id=session_id, user_id=user.id) is None:
        raise _session_not_found(session_id)
    context = await session_repo.load_session_context(session, session_id)
    if context is None:
        raise _session_not_found(session_id)
    identity = context["identity"]
    return SessionInfo(
        session_id=session_id,
        company_name=context["company_name"],
        role_id=context["role_id"],
        role_title=context["role_title"],
        language=context["language"],
        interviewer=InterviewerDisplay(
            name=identity["name"], title=identity["title"], voice_gender=identity["voice_gender"]
        ),
        question_count=len(context["questions"]),
        duration_minutes=context["duration_minutes"],
        ended=context["ended"],
        good_to_know=[GoodToKnowItem(**i) for i in await good_to_know_repo.for_role(session, context["role_id"])],
    )
