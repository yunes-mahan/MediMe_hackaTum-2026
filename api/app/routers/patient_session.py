"""Calls with a patient: start, pre-call info, Realtime token with the patient prompt.

The case is read from the graph once, when the token is minted, and turned into
the patient prompt; nothing is looked up during the call. The browser saves the
transcript with POST /patient-sessions/{id}/end.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from openai import OpenAIError
from pydantic import ValidationError
from neo4j import AsyncSession
from pydantic import BaseModel, Field

from app.services import ai_key
from app.auth import current_user
from app.config import Settings, get_settings
from app.graph.driver import get_neo4j_session
from app.graph.repositories import patient_case as case_repo
from app.graph.repositories import patient_session as repo
from app.schemas.call import CallEndIn, CallEndOut, TranscriptLineIn
from app.schemas.patient_case import CaseChart
from app.schemas.realtime import FindingOut, RealtimeTokenResponse
from app.schemas.user import UserOut
from app.graph.repositories import practice_attempt
from app.services import body_language, case_feedback, recordings, skills_progress
from app.services.openai_client import get_openai_client
from app.services.realtime_tokens import mint_client_secret, webrtc_url
from app.services import case_media
from app.services.patient_prompt import Finding, build_patient_prompt, build_patient_transcription_prompt, patient_tools

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/patient-sessions", tags=["patient sessions"])

SessionLanguage = Literal["de", "en"]


class StartIn(BaseModel):
    case_id: str = Field(..., pattern=r"^[a-z0-9-]{1,80}$")
    language: SessionLanguage | None = Field(None, description="Consultation language; default = the case's")


class StartOut(BaseModel):
    session_id: str
    started_at: datetime


class PatientSessionInfo(BaseModel):
    session_id: str
    language: SessionLanguage
    duration_minutes: int
    ended: bool
    has_feedback: bool
    has_recording: bool = False
    end_reason: str | None = None
    started_at: datetime | None = None
    transcript: list[TranscriptLineIn] = Field(default_factory=list, description="Once the call is saved")
    case: CaseChart


class NoteItem(BaseModel):
    text: str = Field(..., min_length=1, max_length=200)
    done: bool = False


class Notes(BaseModel):
    """The student's own notes for a call: free text and a checklist (e.g. questions not to forget)."""

    text: str = Field("", max_length=5000)
    items: list[NoteItem] = Field(default_factory=list, max_length=40)


class NotesOut(Notes):
    from_previous: bool = Field(False, description="Not saved yet: the open items of the last call with this patient")


class RecordingUploadIn(BaseModel):
    size: int = Field(..., gt=0)
    content_type: str = Field(..., max_length=100)


class RecordingUploadOut(BaseModel):
    upload_url: str
    headers: dict[str, str]


class RecordingOut(BaseModel):
    url: str
    content_type: str | None


class MySession(BaseModel):
    session_id: str
    case_id: str
    case_title: str
    patient_name: str
    language: SessionLanguage
    started_at: datetime
    ended: bool
    score: int | None
    duration_ms: int | None = None
    end_reason: str | None = None
    has_recording: bool = False
    shares: int = 0


class CaseProgress(BaseModel):
    case_id: str
    specialty: str
    attempts: int
    best_score: int | None
    done: bool


def _not_found() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, "Session not found")


@router.post("", status_code=201, response_model=StartOut)
async def start(
    body: StartIn, session: AsyncSession = Depends(get_neo4j_session), user: UserOut = Depends(current_user)
) -> StartOut:
    chart = await case_repo.get_chart(session, body.case_id)
    if chart is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Case not found")
    created = await repo.create(
        session, user_id=user.id, case_id=body.case_id, language=body.language or chart.language,
        duration_minutes=chart.time_limit_minutes, retention_days=user.retention_days,
    )
    if created is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Case not found")
    return StartOut(session_id=created[0], started_at=created[1])


@router.get("", response_model=list[MySession])
async def my_sessions(
    session: AsyncSession = Depends(get_neo4j_session), user: UserOut = Depends(current_user)
) -> list[MySession]:
    return [MySession(**row) for row in await repo.list_mine(session, user.id)]


@router.get("/progress", response_model=list[CaseProgress])
async def my_progress(
    session: AsyncSession = Depends(get_neo4j_session), user: UserOut = Depends(current_user)
) -> list[CaseProgress]:
    """Per published case: best score, attempts, done (score of 70 or more)."""
    return [CaseProgress(**row) for row in await repo.progress(session, user.id)]


class TrendPoint(BaseModel):
    session_id: str
    case_id: str
    case_title: str
    started_at: datetime
    score: int


class AreaOut(BaseModel):
    key: str
    label: str
    score: int
    items: int
    advice: str
    practise: dict | None = Field(None, description="Weak areas: a patient that practises it {case_id, title}")


class PracticePoint(BaseModel):
    created_at: datetime
    rating: int


class Insights(BaseModel):
    """How the student is doing over time: computed from stored feedback."""

    calls_graded: int
    average_score: int | None
    best_score: int | None
    key_facts_average: int | None
    trend: list[TrendPoint]
    areas: list[AreaOut]
    strengths: list[AreaOut]
    weaknesses: list[AreaOut]
    practice_count: int
    practice_average: float | None
    practice_trend: list[PracticePoint]


@router.get("/insights", response_model=Insights)
async def insights(
    session: AsyncSession = Depends(get_neo4j_session), user: UserOut = Depends(current_user)
) -> Insights:
    """Trend, skill areas, strengths and what to work on, from the stored feedback (no AI call)."""
    rows = await repo.graded(session, user.id)
    feedbacks = [json.loads(r["feedback_json"]) for r in rows]
    areas = skills_progress.area_scores([{"checklist": f.get("checklist", [])} for f in feedbacks])
    rated = [a for a in areas if a.items >= skills_progress.MIN_ITEMS and a.key != skills_progress.OTHER]
    strengths = sorted([a for a in rated if a.score >= case_feedback.PASS_SCORE], key=lambda a: -a.score)[:3]
    weak = sorted([a for a in rated if a.score < case_feedback.PASS_SCORE], key=lambda a: a.score)[:3]
    weaknesses = []
    for a in weak:
        suggestion = await repo.open_case_for_tasks(session, user.id, skills_progress.AREAS[a.key]["tasks"])
        weaknesses.append(AreaOut(**vars(a), practise=suggestion))
    attempts = sorted(await practice_attempt.list_mine(session, user.id), key=lambda x: x["created_at"])
    ratings = [a["feedback"].get("rating") for a in attempts if a["feedback"].get("rating")]
    scores = [r["score"] for r in rows if r["score"] is not None]
    facts = [f["key_facts_score"] for f in feedbacks if f.get("key_facts_score") is not None]
    return Insights(
        calls_graded=len(rows),
        average_score=round(sum(scores) / len(scores)) if scores else None,
        best_score=max(scores) if scores else None,
        key_facts_average=round(sum(facts) / len(facts)) if facts else None,
        trend=[TrendPoint(**{k: r[k] for k in ("session_id", "case_id", "case_title", "started_at", "score")})
               for r in rows if r["score"] is not None],
        areas=[AreaOut(**vars(a)) for a in areas],
        strengths=[AreaOut(**vars(a)) for a in strengths],
        weaknesses=weaknesses,
        practice_count=len(attempts),
        practice_average=round(sum(ratings) / len(ratings), 1) if ratings else None,
        practice_trend=[PracticePoint(created_at=a["created_at"], rating=a["feedback"]["rating"])
                        for a in attempts if a["feedback"].get("rating")],
    )


@router.get("/{session_id}", response_model=PatientSessionInfo)
async def info(
    session_id: str, session: AsyncSession = Depends(get_neo4j_session), user: UserOut = Depends(current_user)
) -> PatientSessionInfo:
    found = await repo.get(session, session_id=session_id, user_id=user.id)
    if found is None:
        raise _not_found()
    # Drafts too: a case unpublished after the call started still shows its chart to the owner.
    # After the call, the results of the visit (after_call records) are part of the file.
    chart = await case_repo.get_chart(session, found["case_id"], include_drafts=True, include_after_call=found["ended"])
    if chart is None:
        raise _not_found()
    return PatientSessionInfo(
        session_id=session_id, language=found["language"], duration_minutes=found["duration_minutes"],
        ended=found["ended"], has_feedback=found["feedback_json"] is not None,
        has_recording=found.get("recording_name") is not None, end_reason=found.get("end_reason"),
        started_at=found.get("started_at"),
        transcript=[TranscriptLineIn(**line) for line in json.loads(found["transcript_json"])] if found.get("transcript_json") else [],
        case=chart,
    )


@router.delete("/{session_id}", status_code=204)
async def delete_call(
    session_id: str, session: AsyncSession = Depends(get_neo4j_session), user: UserOut = Depends(current_user)
) -> None:
    """Remove a conversation from the history, with its recording. A patient marked done stays done."""
    deleted, recording = await repo.delete_mine(session, session_id=session_id, user_id=user.id)
    if not deleted:
        raise _not_found()
    try:
        await recordings.delete(recording)
    except Exception:
        logger.exception("Could not delete recording %s; left for the cleanup", recording)


@router.post("/{session_id}/realtime-token", response_model=RealtimeTokenResponse)
async def realtime_token(
    session_id: str,
    settings: Settings = Depends(get_settings),
    session: AsyncSession = Depends(get_neo4j_session),
    user: UserOut = Depends(current_user),
) -> RealtimeTokenResponse:
    found = await repo.get(session, session_id=session_id, user_id=user.id)
    if found is None:
        raise _not_found()
    if found["ended"]:
        raise HTTPException(status.HTTP_409_CONFLICT, "This call has already ended. Start a new one.")
    case = await case_repo.get_full(session, found["case_id"])
    if case is None:
        raise _not_found()
    sim = case.simulation
    # Examination media by short id: the model calls show_finding("f1"), the browser shows the file.
    media = [m for m in await case_repo.list_media(session, case.id) if m.kind != "scan"]
    findings = [
        Finding(id=f"f{i + 1}", kind="image" if m.kind == "finding_image" else "sound", title=m.title,
                trigger=m.trigger or f"the doctor asks to {'see' if m.kind == 'finding_image' else 'hear'} this")
        for i, m in enumerate(media)
    ]
    payload = {
        "session": {
            "type": "realtime",
            "model": settings.openai_model_realtime,
            "instructions": build_patient_prompt(case, session_language=found["language"], findings=findings),
            "output_modalities": ["audio"],
            "audio": {
                "output": {"voice": sim.voice, "speed": sim.speed},
                "input": {
                    # No language hint: filler words and language switches stay in the transcript.
                    "transcription": {
                        "model": settings.openai_model_transcription,
                        "prompt": build_patient_transcription_prompt(case),
                    },
                    # Waits for the end of a thought, so a thinking pause does not cut the student off.
                    "turn_detection": {"type": "semantic_vad", "eagerness": "low"},
                    "noise_reduction": {"type": "near_field"},
                },
            },
            # Only browser-side tools: show a finding the browser already has, or leave. No lookups, no lag.
            "tools": patient_tools(findings),
        }
    }
    client_secret, expires_at = await mint_client_secret(settings, payload)
    return RealtimeTokenResponse(
        client_secret=client_secret,
        expires_at=expires_at,
        webrtc_url=webrtc_url(),
        deployment=settings.openai_model_realtime,
        voice=sim.voice,
        duration_minutes=found["duration_minutes"],
        findings={
            f.id: FindingOut(
                kind=f.kind, title=f.title, url=case_media.read_link(m.url),
                # Seed media keep their image credit in the description; admin descriptions are not shown.
                credit=m.description if m.source == "seed" else None,
            )
            for f, m in zip(findings, media)
        },
    )


@router.post("/{session_id}/end", response_model=CallEndOut)
async def end_call(
    session_id: str,
    body: CallEndIn,
    session: AsyncSession = Depends(get_neo4j_session),
    user: UserOut = Depends(current_user),
) -> CallEndOut:
    """Save the transcript when the call ends. Safe to call more than once: the first one counts."""
    saved = await repo.end(session, session_id=session_id, user_id=user.id, body=body)
    if saved is None:
        raise _not_found()
    return CallEndOut(session_id=session_id, **saved)


@router.get("/{session_id}/notes", response_model=NotesOut)
async def get_notes(
    session_id: str, session: AsyncSession = Depends(get_neo4j_session), user: UserOut = Depends(current_user)
) -> NotesOut:
    """This call's notes; before the first save, the unticked items of the last call with this patient."""
    exists, notes, previous = await repo.get_notes(session, session_id=session_id, user_id=user.id)
    if not exists:
        raise _not_found()
    if notes:
        return NotesOut(**json.loads(notes))
    if previous:
        items = [i for i in Notes(**json.loads(previous)).items if not i.done]
        return NotesOut(items=items, from_previous=bool(items))
    return NotesOut()


@router.put("/{session_id}/notes", response_model=Notes)
async def set_notes(
    session_id: str, body: Notes, session: AsyncSession = Depends(get_neo4j_session),
    user: UserOut = Depends(current_user),
) -> Notes:
    """Saved before, during and after the call; kept with the conversation in the history."""
    if not await repo.set_notes(session, session_id=session_id, user_id=user.id, notes_json=body.model_dump_json()):
        raise _not_found()
    return body


class BodyLanguageIn(BaseModel):
    doctor: str = Field("", max_length=2000, description="What the doctor said last")
    patient: str = Field(..., min_length=1, max_length=2000, description="What the patient is saying now")


@router.post("/{session_id}/body-language", response_model=body_language.BodyLanguage)
async def choose_body_language(
    session_id: str, body: BodyLanguageIn, session: AsyncSession = Depends(get_neo4j_session),
    user: UserOut = Depends(current_user), settings: Settings = Depends(get_settings),
) -> body_language.BodyLanguage:
    """Mood, gesture and facial reaction of a 3D avatar for one answer, chosen while the patient speaks."""
    found = await repo.get(session, session_id=session_id, user_id=user.id)
    if found is None:
        raise _not_found()
    if found["ended"]:
        raise HTTPException(status.HTTP_409_CONFLICT, "The conversation has ended")
    case = await case_repo.get_full(session, found["case_id"])
    if case is None or not case.simulation.avatar:
        raise _not_found()
    if ai_key.missing():
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "The OpenAI API key is not set up yet.")
    try:
        return await body_language.choose(
            get_openai_client(), settings.openai_model_body_language or settings.openai_model_feedback, case,
            doctor=body.doctor, patient=body.patient,
        )
    except (OpenAIError, ValidationError) as exc:
        logger.warning("Body language failed for %s: %s", session_id, exc)
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Could not choose the body language.") from exc


@router.post("/{session_id}/recording/upload-url", response_model=RecordingUploadOut)
async def recording_upload_url(
    session_id: str,
    body: RecordingUploadIn,
    session: AsyncSession = Depends(get_neo4j_session),
    user: UserOut = Depends(current_user),
) -> RecordingUploadOut:
    """Opt-in: only when the student clicks Save. A write link for this one file."""
    found = await repo.get(session, session_id=session_id, user_id=user.id)
    if found is None or not found["ended"]:
        raise _not_found()
    if body.size > recordings.MAX_BYTES:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "The recording is larger than 500 MB.")
    if recordings.base_type(body.content_type) not in recordings.ALLOWED_TYPES:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "This browser's recording format is not supported.")
    url = recordings.upload_link(recordings.name_for(user.id, session_id))
    return RecordingUploadOut(upload_url=url, headers={"Content-Type": body.content_type})


@router.post("/{session_id}/recording/complete", status_code=204)
async def recording_complete(
    session_id: str, session: AsyncSession = Depends(get_neo4j_session), user: UserOut = Depends(current_user)
) -> None:
    """Checks the uploaded file; only a valid recording is attached to the call."""
    name = recordings.name_for(user.id, session_id)
    if await repo.get(session, session_id=session_id, user_id=user.id) is None:
        raise _not_found()
    try:
        stored = await recordings.verify(name)
    except recordings.RecordingRejected as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    if not await repo.set_recording(
        session, session_id=session_id, user_id=user.id, name=name, size=stored.size, content_type=stored.content_type
    ):
        await recordings.delete(name)
        raise _not_found()


@router.get("/{session_id}/recording", response_model=RecordingOut)
async def recording(
    session_id: str, session: AsyncSession = Depends(get_neo4j_session), user: UserOut = Depends(current_user)
) -> RecordingOut:
    found = await repo.get(session, session_id=session_id, user_id=user.id)
    if found is None or not found.get("recording_name"):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No recording")
    return RecordingOut(url=recordings.view_link(found["recording_name"]), content_type=found.get("recording_type"))


@router.get("/{session_id}/feedback", response_model=case_feedback.CaseFeedback)
async def get_feedback(
    session_id: str, session: AsyncSession = Depends(get_neo4j_session), user: UserOut = Depends(current_user)
) -> case_feedback.CaseFeedback:
    found = await repo.get(session, session_id=session_id, user_id=user.id)
    if found is None or found["feedback_json"] is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No feedback yet")
    return case_feedback.CaseFeedback(**json.loads(found["feedback_json"]))


@router.post("/{session_id}/feedback", response_model=case_feedback.CaseFeedback)
async def create_feedback(
    session_id: str, session: AsyncSession = Depends(get_neo4j_session), user: UserOut = Depends(current_user)
) -> case_feedback.CaseFeedback:
    """Grade the saved conversation once; asking again returns the stored feedback."""
    found = await repo.get(session, session_id=session_id, user_id=user.id)
    if found is None:
        raise _not_found()
    if found["feedback_json"]:
        return case_feedback.CaseFeedback(**json.loads(found["feedback_json"]))
    if not found["ended"] or not found["transcript_json"]:
        raise HTTPException(status.HTTP_409_CONFLICT, "The conversation has not been saved yet")
    case = await case_repo.get_full(session, found["case_id"])
    if case is None:
        raise _not_found()
    lines = [TranscriptLineIn(**line) for line in json.loads(found["transcript_json"])]
    if ai_key.missing():
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Feedback is not set up yet: an admin adds the OpenAI API key under Manage → AI key.")
    try:
        feedback = await case_feedback.grade(
            get_openai_client(), case, lines, found["language"], patient_left=found.get("end_reason") == "patient_left"
        )
    except case_feedback.NothingToGrade as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    except (OpenAIError, ValidationError, ValueError, RuntimeError) as exc:
        logger.exception("Case feedback failed for %s", session_id)
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Could not create the feedback. Please try again.") from exc
    stored = await repo.save_feedback(
        session, session_id=session_id, user_id=user.id, feedback_json=feedback.model_dump_json(),
        score=feedback.score, pass_score=case_feedback.PASS_SCORE,
    )
    return case_feedback.CaseFeedback(**json.loads(stored)) if stored else feedback
