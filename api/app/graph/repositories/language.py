"""Resolve the default interview language from the graph."""
from __future__ import annotations

import logging

from neo4j import AsyncSession

from app.schemas.language import (
    DEFAULT_LANGUAGE,
    SUPPORTED_LANGUAGES,
    LanguageDefaultOut,
)

logger = logging.getLogger(__name__)

FETCH_LANGUAGES = """
MATCH (c:Company)-[:HAS_ROLE]->(r:Role {id: $role_id})
OPTIONAL MATCH (r)-[:HAS_PROJECT]->(p:Project {id: $project_id})
OPTIONAL MATCH (c)<-[:WORKS_AT]-(iv:Interviewer {id: $interviewer_id})
RETURN
    iv.language AS interviewer,
    p.language  AS project,
    r.language  AS role,
    c.language  AS company
"""

# Most specific first: an interviewer's language beats the project's, and so on.
_RESOLUTION_ORDER = ("interviewer", "project", "role", "company")


async def resolve_default_language(
    session: AsyncSession,
    *,
    role_id: str,
    project_id: str | None,
    interviewer_id: str | None,
) -> LanguageDefaultOut | None:
    """Return the most specific supported language, or None if the role doesn't exist."""
    result = await session.run(
        FETCH_LANGUAGES,
        role_id=role_id,
        project_id=project_id or "__none__",
        interviewer_id=interviewer_id or "__none__",
    )
    record = await result.single()
    if record is None:
        return None

    for source in _RESOLUTION_ORDER:
        value = record[source]
        if value is None:
            continue
        code = str(value).strip().lower()
        if code in SUPPORTED_LANGUAGES:
            return LanguageDefaultOut(language=code, source=source)
        # Bad data in the graph shouldn't break the interview; skip and keep looking.
        logger.warning(
            "Ignoring unsupported language %r on %s (role %s)", value, source, role_id
        )

    return LanguageDefaultOut(language=DEFAULT_LANGUAGE, source="default")
