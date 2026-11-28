"""Activity log repository: entries newest first, removed accounts nameless, failures never raised."""
import asyncio
import json

import neo4j.time

from app.graph.repositories import activity

# conftest replaces activity.record for router tests; keep the real one, taken at import.
real_record = activity.record


class Result:
    def __init__(self, rows):
        self.rows = rows

    async def single(self):
        return self.rows[0]

    async def data(self):
        return self.rows


class Session:
    def __init__(self, *results, fail=False):
        self.results, self.fail, self.queries = list(results), fail, []

    async def run(self, query, **params):
        self.queries.append(params)
        if self.fail:
            raise RuntimeError("database down")
        return Result(self.results.pop(0))


def test_list_maps_dates_and_changes():
    row = {"id": "e1", "at": neo4j.time.DateTime(2026, 11, 10, 9, 0, 0), "actor_id": "a", "actor_name": None,
           "action": "question.edit", "item_kind": "question", "item_id": "q1", "item_label": "Was ist DAX?",
           "company": "Volkswagen", "changes_json": json.dumps({"type": ["technical", "case"]})}
    rows, total = asyncio.run(activity.list_entries(Session([{"n": 1}], [row]), company="Volkswagen"))
    assert total == 1 and rows[0]["changes"] == {"type": ["technical", "case"]}
    assert rows[0]["at"].year == 2026 and rows[0]["actor_name"] is None  # router shows "removed account"


def test_a_failed_write_is_logged_not_raised(caplog):
    asyncio.run(real_record(Session(fail=True), actor_id="a", action="video.add", item_kind="video", item_id="v1"))
    assert "Could not record activity video.add" in caplog.text


def test_changes_are_stored_as_json():
    session = Session([{}])
    asyncio.run(real_record(session, actor_id="a", action="tip.edit", item_kind="tip", item_id="t1",
                                changes={"kind": ["preparation", "format"]}))
    assert json.loads(session.queries[0]["changes"]) == {"kind": ["preparation", "format"]}
