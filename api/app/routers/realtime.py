"""Speech-to-text tokens for dictation (practice answers, describing a new patient)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from neo4j import AsyncSession

from app.config import Settings, get_settings
from app.graph.driver import get_neo4j_session
from app.graph.repositories import patient_case as patient_case_repo
from app.schemas.realtime import TranscriptionTokenRequest, TranscriptionTokenResponse
from app.services.realtime_tokens import mint_client_secret, webrtc_url

router = APIRouter(prefix="/practice", tags=["practice"])

NOTES_PROMPT = "Notes about a fictional patient for medical communication training. Medical vocabulary may be used."


@router.post("/transcription-token", response_model=TranscriptionTokenResponse)
async def mint_transcription_token(
    body: TranscriptionTokenRequest,
    settings: Settings = Depends(get_settings),
    neo4j_session: AsyncSession = Depends(get_neo4j_session),
) -> TranscriptionTokenResponse:
    """Short-lived token for a speech-to-text-only session. No AI voice."""
    prompt = NOTES_PROMPT
    if body.case_id:
        chart = await patient_case_repo.get_chart(neo4j_session, body.case_id)
        if chart is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")
        prompt = (
            f"A medical student answers a patient in a consultation ({chart.title}). "
            "Medical and everyday vocabulary may be used."
        )
    payload = {
        "session": {
            "type": "transcription",
            "audio": {
                "input": {
                    # No language: the student may answer in any language; auto-detect.
                    "transcription": {"model": settings.openai_model_transcription, "prompt": prompt},
                    # Short segments so text appears soon after each phrase.
                    "turn_detection": {"type": "server_vad", "silence_duration_ms": 700},
                    "noise_reduction": {"type": "near_field"},
                },
            },
        }
    }
    client_secret, expires_at = await mint_client_secret(settings, payload)
    return TranscriptionTokenResponse(client_secret=client_secret, expires_at=expires_at, webrtc_url=webrtc_url())
