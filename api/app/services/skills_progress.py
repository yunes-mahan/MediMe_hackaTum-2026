"""A student's progress over time, from the feedback already stored (no AI call).

Every checklist item belongs to one skill area; an area's score is the share of
its items met (partly = half) across all graded calls, newer calls counting
more. The weakest areas come with what to work on and a patient that practises it.
"""
from __future__ import annotations

from dataclasses import dataclass

# Checklist item ids (task templates and case items) -> skill area.
AREAS: dict[str, dict] = {
    "opening": {
        "label": "Opening and setting the scene",
        "advice": "Greet, introduce yourself and start with an open question; for difficult talks, check what the patient already knows first.",
        "tasks": ["history-taking", "breaking-bad-news"],
        "items": {"greet", "open-start", "setting", "perception", "invitation", "permission", "choice", "prior-knowledge", "reason"},
    },
    "gathering": {
        "label": "Gathering information",
        "advice": "Explore the main complaint fully (onset, character, course), then background, medication, family and social history, and red flags.",
        "tasks": ["history-taking"],
        "items": {"explore-complaint", "background", "family-social", "core-symptoms", "explore", "adherence", "adherence-metformin",
                  "allergy-ponv", "red-flags-chest", "red-flags-airway", "neuro-red-flags", "thunderclap"},
    },
    "empathy": {
        "label": "Patient's perspective and empathy",
        "advice": "Ask about ideas, concerns and expectations; name the feeling you notice and give it room before moving on.",
        "tasks": ["difficult-emotions", "breaking-bad-news", "lifestyle-counselling"],
        "items": {"ice", "empathy", "emotions", "name-emotion", "validate", "silence", "anaesthesia-fear", "preferences",
                  "ambivalence", "oars", "no-lecturing", "partner", "support"},
    },
    "explaining": {
        "label": "Explaining clearly",
        "advice": "Use plain words and small chunks; give numbers in a form people understand (3 in 1000) and adapt to the patient's language level.",
        "tasks": ["informed-consent", "medication-counselling"],
        "items": {"plain-language", "knowledge", "procedure", "risks", "alternatives", "purpose", "how-to-take", "side-effects",
                  "options", "word-cancer", "simple-language", "interpreter", "epe", "driving", "rash-warning"},
    },
    "understanding": {
        "label": "Checking understanding and deciding together",
        "advice": "Summarise, ask the patient to say back what they will do (teach-back) and agree the next step together.",
        "tasks": ["shared-decision-making", "informed-consent"],
        "items": {"teach-back", "understanding", "questions", "decide", "voluntary", "goal", "summary"},
    },
    "closing": {
        "label": "Closing and safety-netting",
        "advice": "End with a clear plan, warning signs and when to come back or call for help; ask directly about risk when it matters.",
        "tasks": ["difficult-emotions", "medication-counselling"],
        "items": {"close", "strategy", "warnings", "warning-signs", "safety", "suicide-question"},
    },
}
OTHER = "other"
VALUE = {"met": 1.0, "partly": 0.5, "missed": 0.0}
MIN_ITEMS = 2  # an area needs at least this many rated items to count as weak or strong


def area_of(item_id: str) -> str:
    for key, area in AREAS.items():
        if item_id in area["items"]:
            return key
    return OTHER


@dataclass
class AreaScore:
    key: str
    label: str
    score: int  # 0-100
    items: int
    advice: str


def area_scores(calls: list[dict]) -> list[AreaScore]:
    """calls: oldest first, each with 'checklist' [{id, rating, weight}]. Newer calls weigh more."""
    totals: dict[str, list[float]] = {}
    for n, call in enumerate(calls):
        recency = 1.0 + n / max(1, len(calls) - 1) if len(calls) > 1 else 1.0  # 1.0 (oldest) .. 2.0 (newest)
        for item in call["checklist"]:
            if item.get("rating") == "not_applicable":
                continue  # the situation never came up: neither good nor bad
            weight = item.get("weight", 1) * recency
            t = totals.setdefault(area_of(item["id"]), [0.0, 0.0, 0])
            t[0] += weight * VALUE.get(item["rating"], 0.0)
            t[1] += weight
            t[2] += 1
    out = []
    for key, (got, possible, count) in totals.items():
        area = AREAS.get(key)
        out.append(AreaScore(
            key=key, label=area["label"] if area else "Case-specific points", score=round(100 * got / possible) if possible else 0,
            items=count, advice=area["advice"] if area else "Read the case's checklist items in the feedback and try the patient again.",
        ))
    order = list(AREAS) + [OTHER]
    return sorted(out, key=lambda a: order.index(a.key))
