"""Activity log: who did what in the admin area. Kept KEEP_DAYS."""
from __future__ import annotations

import json
import logging
from typing import Any
from uuid import uuid4

from neo4j import AsyncSession

logger = logging.getLogger(__name__)

KEEP_DAYS = 365
PAGE_SIZE = 50


async def record(
    session: AsyncSession,
    *,
    actor_id: str,
    action: str,
    item_kind: str,
    item_id: str,
    item_label: str | None = None,
    company: str | None = None,
    changes: dict[str, Any] | None = None,
) -> None:
    """Called after a successful change. A failure here is logged, never raised:
    the change itself is already done and must not look failed to the person."""
    try:
        await session.run(
            """CREATE (:ActivityEntry {
                   id: $id, at: datetime(), actor_id: $actor_id, action: $action,
                   item_kind: $item_kind, item_id: $item_id, item_label: $item_label,
                   company: $company, changes_json: $changes
               })""",
            id=str(uuid4()),
            actor_id=actor_id,
            action=action,
            item_kind=item_kind,
            item_id=item_id,
            item_label=(item_label or "")[:300] or None,
            company=company,
            changes=json.dumps(changes, ensure_ascii=False, default=str) if changes else None,
        )
    except Exception:  # noqa: BLE001
        logger.exception("Could not record activity %s on %s %s by %s", action, item_kind, item_id, actor_id)


async def list_entries(
    session: AsyncSession,
    *,
    actor_id: str | None = None,
    company: str | None = None,
    action_prefix: str | None = None,
    page: int = 1,
) -> tuple[list[dict], int]:
    """Newest first. The name is looked up now, so a removed account shows none."""
    where = """
        WHERE ($actor_id IS NULL OR e.actor_id = $actor_id)
          AND ($company IS NULL OR e.company = $company)
          AND ($action_prefix IS NULL OR e.action STARTS WITH $action_prefix)"""
    params = {"actor_id": actor_id, "company": company, "action_prefix": action_prefix}
    total = (await (await session.run(f"MATCH (e:ActivityEntry) {where} RETURN count(e) AS n", **params)).single())["n"]
    rows = await (
        await session.run(
            f"""MATCH (e:ActivityEntry) {where}
                WITH e ORDER BY e.at DESC SKIP $skip LIMIT $limit
                OPTIONAL MATCH (u:User {{id: e.actor_id}})
                RETURN e.id AS id, e.at AS at, e.actor_id AS actor_id, u.name AS actor_name,
                       e.action AS action, e.item_kind AS item_kind, e.item_id AS item_id,
                       e.item_label AS item_label, e.company AS company, e.changes_json AS changes_json""",
            **params, skip=(page - 1) * PAGE_SIZE, limit=PAGE_SIZE,
        )
    ).data()
    for row in rows:
        row["at"] = row["at"].to_native()
        changes = row.pop("changes_json")
        row["changes"] = json.loads(changes) if changes else None
    return rows, total


async def delete_old(session: AsyncSession) -> int:
    record_ = await (
        await session.run(
            """MATCH (e:ActivityEntry) WHERE e.at < datetime() - duration({days: $keep})
               WITH e LIMIT 10000 DETACH DELETE e RETURN count(*) AS n""",
            keep=KEEP_DAYS,
        )
    ).single()
    return record_["n"] if record_ else 0
