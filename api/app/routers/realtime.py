"""HTTP routes that mint ephemeral tokens for browser-side Realtime sessions."""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone

import httpx
from azure.identity import DefaultAzureCredential, get_bearer_token_provider
from fastapi import APIRouter, Depends, HTTPException, status
from neo4j import AsyncSession

from app.config import Settings, get_settings
from app.graph.driver import get_neo4j_session
from app.graph.repositories import role as role_repo
from app.graph.repositories import good_to_know as good_to_know_repo
from app.graph.repositories import session as session_repo
from app.schemas.realtime import (
    QuestionMaterial,
    RealtimeTokenRequest,
    RealtimeTokenResponse,
    TranscriptionTokenRequest,
    TranscriptionTokenResponse,
)
from app.services.system_prompt import (
    build_interview_system_prompt,
    build_transcription_prompt,
    NOTES_TRANSCRIPTION_PROMPT,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/session", tags=["session"])
practice_router = APIRouter(prefix="/practice", tags=["practice"])

_credential = DefaultAzureCredential()
_token_provider = get_bearer_token_provider(
    _credential, "https://cognitiveservices.azure.com/.default"
)


def _webrtc_url(settings: Settings) -> str:
    return f"{settings.azure_openai_endpoint.rstrip('/')}/openai/v1/realtime/calls"


async def _mint_client_secret(settings: Settings, payload: dict) -> tuple[str, datetime]:
    """Exchange our Entra ID token for a short-lived browser token for one Realtime session."""
    # get_bearer_token_provider is synchronous and may do network I/O on refresh.
    aad_token = await asyncio.to_thread(_token_provider)
    url = f"{settings.azure_openai_endpoint.rstrip('/')}/openai/v1/realtime/client_secrets"

    async with httpx.AsyncClient(timeout=30.0) as http:
        resp = await http.post(
            url,
            headers={
                "Authorization": f"Bearer {aad_token}",
                "Content-Type": "application/json",
            },
            json=payload,
        )

    if resp.status_code >= 400:
        logger.error(
            "Realtime client_secret mint failed: %s %s", resp.status_code, resp.text
        )
        # Azure's error body stays in our logs; the browser gets a generic message.
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Could not start the voice session. Please try again.",
        )

    data = resp.json()
    return data["value"], datetime.fromtimestamp(data["expires_at"], tz=timezone.utc)


# Like screen sharing in a real call: what a question shows the candidate (its
# image and/or code) takes the main tile while that question is discussed.
MATERIAL_TOOLS = [
    {
        "type": "function",
        "name": "show_material",
        "description": "Show the candidate the image and/or code of a main question, right before asking it.",
        "parameters": {
            "type": "object",
            "properties": {
                "position": {
                    "type": "integer",
                    "description": "Position of the main question in the list",
                }
            },
            "required": ["position"],
        },
    },
    {
        "type": "function",
        "name": "hide_material",
        "description": "Stop showing the question's image and/or code when moving on to the next question.",
        "parameters": {"type": "object", "properties": {}},
    },
]


def _material(q) -> QuestionMaterial | None:
    """What show_material puts on the main stage for this question, if anything."""
    if not (q.image_id or q.code_snippet):
        return None
    return QuestionMaterial(image_id=q.image_id, code=q.code_snippet, code_language=q.code_language)


def _transcription_terms(context: dict) -> list[str]:
    """Proper nouns the transcriber is likely to misspell."""
    terms: list[str] = []
    if context["interviewer"]:
        terms.append(context["interviewer"].name)
    if context["project_name"]:
        terms.append(context["project_name"])
    terms.extend(context["project_tech_stack"])
    return terms


@router.post("/realtime-token", response_model=RealtimeTokenResponse)
async def mint_realtime_token(
    body: RealtimeTokenRequest,
    settings: Settings = Depends(get_settings),
    neo4j_session: AsyncSession = Depends(get_neo4j_session),
) -> RealtimeTokenResponse:
    """Load a session's context, build the system prompt, and return token + config."""
    context = await session_repo.load_session_context(
        neo4j_session, body.session_id
    )
    if context is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Session '{body.session_id}' not found",
        )

    if not context["questions"]:
        # Sessions created before questions were frozen on the session.
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This session has no questions attached. Start a new interview.",
        )

    system_prompt = build_interview_system_prompt(
        company_name=context["company_name"],
        company_industry=context["company_industry"],
        company_hq=context["company_hq"],
        company_website=context["company_website"],
        role_title=context["role_title"],
        interviewer=context["interviewer"],
        interviewer_name=context["identity"]["name"],
        interviewer_title=context["identity"]["title"],
        questions=context["questions"],
        language=context["language"],
        project_context=context["project_context"],
        skills=context["skills"],
        duration_minutes=context["duration_minutes"],
        good_to_know=[
            item["text"]
            for item in sorted(
                await good_to_know_repo.for_role(neo4j_session, context["role_id"]),
                key=lambda item: item["scope"] != "company",  # company first, then role
            )
        ],
    )

    payload = {
        "session": {
            "type": "realtime",
            "model": settings.azure_openai_realtime_deployment,
            "instructions": system_prompt,
            "output_modalities": ["audio"],
            "audio": {
                "output": {"voice": context["identity"]["voice"], "speed": settings.azure_openai_realtime_speed},
                "input": {
                    # gpt-realtime does not return text for the candidate's audio
                    # on its own; a separate transcription model produces it.
                    "transcription": {
                        "model": settings.azure_openai_transcription_model,
                        # No language hint on purpose: with one, the model cleans up
                        # filler words ("um", "äh") that feedback needs. Auto-detect
                        # keeps them (same as Practice dictation).
                        # Context so names and jargon (e.g. "BMW") are spelled right.
                        "prompt": build_transcription_prompt(
                            company_name=context["company_name"],
                            role_title=context["role_title"],
                            terms=_transcription_terms(context),
                        ),
                    },
                    # semantic_vad decides end-of-turn from what was said, not just
                    # silence, so thinking pauses don't cut the candidate off.
                    # "low" eagerness = wait as long as possible, like a real interviewer.
                    "turn_detection": {
                        "type": "semantic_vad",
                        "eagerness": "low",
                    },
                    # Filters background noise (office chatter, typing) before
                    # turn detection, so it is not mistaken for the candidate.
                    "noise_reduction": {"type": "near_field"},
                },
            },
            # Image tools only when a question has an image: offered without one,
            # the model sometimes calls them anyway and then repeats itself.
            "tools": [
                *(MATERIAL_TOOLS if any(_material(q) for q in context["questions"]) else []),
                {
                    "type": "function",
                    "name": "end_interview",
                    "description": "Call this when the interview is complete. No parameters.",
                    "parameters": {
                        "type": "object",
                        "properties": {},
                    },
                }
            ],
        }
    }

    client_secret, expires_at = await _mint_client_secret(settings, payload)

    return RealtimeTokenResponse(
        client_secret=client_secret,
        expires_at=expires_at,
        webrtc_url=_webrtc_url(settings),
        deployment=settings.azure_openai_realtime_deployment,
        voice=context["identity"]["voice"],
        duration_minutes=context["duration_minutes"],
        question_materials={
            q.position: material for q in context["questions"] if (material := _material(q))
        },
    )

@practice_router.post("/transcription-token", response_model=TranscriptionTokenResponse)
async def mint_transcription_token(
    body: TranscriptionTokenRequest,
    settings: Settings = Depends(get_settings),
    neo4j_session: AsyncSession = Depends(get_neo4j_session),
) -> TranscriptionTokenResponse:
    """Short-lived token for a speech-to-text-only session (Practice dictation, or
    notes spoken from memory when contributing: then without a role). No AI voice."""
    prompt = NOTES_TRANSCRIPTION_PROMPT
    if body.role_id:
        context = await role_repo.fetch_role_context(
            neo4j_session, role_id=body.role_id, project_id=body.project_id
        )
        if context is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Role '{body.role_id}' not found",
            )
        prompt = build_transcription_prompt(
            company_name=context["company_name"],
            role_title=context["role_title"],
            terms=[context["project_name"], *context["project_tech_stack"]] if context["project_name"] else [],
        )

    payload = {
        "session": {
            "type": "transcription",
            "audio": {
                "input": {
                    # No language: the candidate may answer in any language; auto-detect.
                    "transcription": {
                        "model": settings.azure_openai_transcription_model,
                        "prompt": prompt,
                    },
                    # Short segments so text appears soon after each phrase.
                    "turn_detection": {"type": "server_vad", "silence_duration_ms": 700},
                    "noise_reduction": {"type": "near_field"},
                },
            },
        }
    }

    client_secret, expires_at = await _mint_client_secret(settings, payload)
    return TranscriptionTokenResponse(
        client_secret=client_secret,
        expires_at=expires_at,
        webrtc_url=_webrtc_url(settings),
    )
