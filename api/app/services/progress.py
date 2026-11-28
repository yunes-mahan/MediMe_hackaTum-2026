"""Turns a person's AI reports into the Progress numbers. Pure functions, no I/O."""
from __future__ import annotations

import logging
from collections import defaultdict
from statistics import mean

from pydantic import ValidationError

from app.schemas.interview_feedback import InterviewFeedbackResponse
from app.schemas.progress import (
    QUESTION_TYPES,
    RELIABLE_FROM,
    PhaseScores,
    ProgressOut,
    TrendPoint,
    TypeScore,
    WeakQuestion,
)

logger = logging.getLogger(__name__)

LOWEST_COUNT = 3


def _avg(values: list[float]) -> float | None:
    return round(mean(values), 1) if values else None


def compute(rows: list[dict]) -> ProgressOut:
    """rows: oldest first, each with session_id, started_at, company_name, feedback_json, types."""
    trend: list[TrendPoint] = []
    answers: dict[str, list[tuple[int, int]]] = defaultdict(list)
    phases: dict[str, list[int]] = defaultdict(list)
    weak: list[tuple[float, int, WeakQuestion]] = []

    for index, row in enumerate(rows):
        try:
            report = InterviewFeedbackResponse.model_validate_json(row["feedback_json"]).feedback
        except ValidationError:
            logger.warning("Progress: skipped unreadable report of session %s", row["session_id"])
            continue
        trend.append(TrendPoint(session_id=row["session_id"], started_at=row["started_at"],
                                company_name=row["company_name"], overall_score=report.overall_score))
        for name, score in (("introduction", report.introduction.score), ("delivery", report.delivery.score),
                            ("candidate_questions", report.candidate_questions.score)):
            if score is not None:
                phases[name].append(score)
        for q in report.questions:
            if not q.asked or q.relevance is None or q.quality is None:
                continue
            qtype = row["types"].get(q.question_id)
            qtype = qtype if qtype in QUESTION_TYPES else "other"
            answers[qtype].append((q.relevance, q.quality))
            weak.append(((q.relevance + q.quality) / 2, -index, WeakQuestion(
                session_id=row["session_id"], started_at=row["started_at"], company_name=row["company_name"],
                question_text=q.question_text, type=qtype, relevance=q.relevance, quality=q.quality)))

    by_type = []
    for qtype in (*QUESTION_TYPES, "other"):
        pairs = answers.get(qtype, [])
        if qtype == "other" and not pairs:
            continue
        relevance, quality = _avg([p[0] for p in pairs]), _avg([p[1] for p in pairs])
        score = _avg([(p[0] + p[1]) / 2 for p in pairs])
        by_type.append(TypeScore(type=qtype, answered=len(pairs), relevance=relevance, quality=quality, score=score))

    scored = [t for t in by_type if t.score is not None]
    # Lowest score; on a tie the type with more answers (more evidence).
    weakest = min(scored, key=lambda t: (t.score, -t.answered)).type if scored else None
    # Lowest first; on a tie the newer interview first (-index ascending = newest).
    weak.sort(key=lambda w: (w[0], w[1]))

    return ProgressOut(
        interviews=len(trend),
        questions_answered=sum(t.answered for t in by_type),
        by_type=by_type,
        weakest_type=weakest,
        phases=PhaseScores(**{name: _avg([float(v) for v in values]) for name, values in phases.items()}),
        trend=trend,
        lowest=[w[2] for w in weak[:LOWEST_COUNT]],
        reliable=len(trend) >= RELIABLE_FROM,
    )
