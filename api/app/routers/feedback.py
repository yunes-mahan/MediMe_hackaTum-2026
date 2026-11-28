"""HTTP routes for feedback on written answers."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from neo4j import AsyncSession

from app.graph.driver import get_neo4j_session
from app.graph.repositories import good_to_know as good_to_know_repo
from app.schemas.feedback import FeedbackRequest, FeedbackResponse
from app.services.azure_openai import get_azure_openai_client
from app.services.feedback import generate_feedback

router = APIRouter(prefix="/feedback", tags=["feedback"])


@router.post("/text", response_model=FeedbackResponse)
async def feedback_on_text_answer(
    body: FeedbackRequest, session: AsyncSession = Depends(get_neo4j_session)
) -> FeedbackResponse:
    """Score a written answer and return structured feedback."""
    # Advice belongs to the main question, not to its follow-ups.
    tips: list[str] = []
    if not body.main_question:
        tips = (await good_to_know_repo.answer_tips(session, [body.question_id])).get(body.question_id, [])
    return await generate_feedback(get_azure_openai_client(), body, tips)
