"""Cleanup runs: every run is logged and recorded, also when it fails; admin sees overdue."""
import asyncio
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.auth import current_user
from app.graph.driver import get_neo4j_session
from app.main import app
from app.routers import maintenance_admin
from app.schemas.user import UserOut
from app.services import cleanup
from app.services.cleanup import CleanupResult


@pytest.fixture
def recorded(monkeypatch):
    runs = []

    async def record(_s, run):
        runs.append(run)

    monkeypatch.setattr(cleanup.maintenance, "record_cleanup_run", record)
    return runs


def test_successful_run_is_recorded_with_counts(monkeypatch, recorded, caplog):
    async def delete_expired(_s):
        return CleanupResult(expired_sessions=2, deleted_recordings=1, unfinished_uploads=1, old_notifications=3)

    monkeypatch.setattr(cleanup, "delete_expired", delete_expired)
    with caplog.at_level("INFO"):
        asyncio.run(cleanup.run_and_record(object(), "job"))
    (run,) = recorded
    assert (run["source"], run["status"], run["expired_sessions"], run["deleted_recordings"], run["orphaned_recordings"],
            run["old_notifications"], run["error"]) == ("job", "ok", 2, 1, 1, 3, None)
    assert "Cleanup (job): deleted 2 expired conversations (1 recordings), 1 unfinished uploads" in caplog.text


def test_empty_run_says_nothing_to_delete(monkeypatch, recorded, caplog):
    async def delete_expired(_s):
        return CleanupResult()

    monkeypatch.setattr(cleanup, "delete_expired", delete_expired)
    with caplog.at_level("INFO"):
        asyncio.run(cleanup.run_and_record(object(), "api"))
    assert recorded[0]["status"] == "ok" and "nothing to delete" in caplog.text


def test_failed_run_is_recorded_and_raised(monkeypatch, recorded):
    async def delete_expired(_s):
        raise ConnectionError("database unreachable")

    monkeypatch.setattr(cleanup, "delete_expired", delete_expired)
    with pytest.raises(ConnectionError):
        asyncio.run(cleanup.run_and_record(object(), "job"))
    assert recorded[0]["status"] == "failed"
    assert recorded[0]["error"] == "ConnectionError: database unreachable"


@pytest.mark.parametrize(("hours_ago", "overdue"), [(5, False), (50, True), (None, True)])
def test_admin_sees_overdue_cleanup(monkeypatch, hours_ago, overdue):
    last = None if hours_ago is None else datetime.now(timezone.utc) - timedelta(hours=hours_ago)

    async def cleanup_runs(_s):
        runs = [] if last is None else [{"id": "r1", "source": "job", "started_at": last, "duration_ms": 900,
                                          "status": "ok", "expired_sessions": 0, "deleted_recordings": 0,
                                          "orphaned_recordings": 0, "old_notifications": 0, "error": None}]
        return runs, last

    monkeypatch.setattr(maintenance_admin.repo, "cleanup_runs", cleanup_runs)
    app.dependency_overrides[get_neo4j_session] = lambda: object()
    app.dependency_overrides[current_user] = lambda: UserOut(
        id="a", email="a@x.com", name="Ada", role="tutor", status="active", permissions=["maintenance"]
    )
    try:
        body = TestClient(app).get("/admin/maintenance/cleanup").json()
    finally:
        app.dependency_overrides.clear()
    assert body["overdue"] is overdue and len(body["runs"]) == (0 if last is None else 1)


def test_expired_calls_and_unfinished_uploads_are_removed(monkeypatch):
    """Expired calls go (recording file first); unfinished video uploads and orphaned recordings too."""
    from datetime import datetime as dt, timezone as tz
    steps = []

    async def zero(_s):
        return 0

    async def expired(_s):
        return [{"id": "c1", "recording_name": "u/r1"}, {"id": "c2", "recording_name": None}]

    async def delete_call(_s, call_id):
        steps.append(("call", call_id))

    async def attached(_s):
        return {"u/kept"}

    async def list_all():
        old = dt(2020, 1, 1, tzinfo=tz.utc)
        return [("u/kept", old), ("u/orphan", old), ("u/fresh", dt.now(tz.utc))]

    async def delete_recording(name):
        steps.append(("recording", name))

    async def stale_pending(_s, older_than):
        return [{"id": "v1", "video_blob": "v1.mp4", "poster_blob": "v1-poster-ab.jpg"}]

    async def delete_file(name):
        steps.append(("file", name))

    async def delete_entry(_s, video_id):
        steps.append(("entry", video_id))

    monkeypatch.setattr(cleanup.patient_session, "expired", expired)
    monkeypatch.setattr(cleanup.patient_session, "delete_call", delete_call)
    monkeypatch.setattr(cleanup.patient_session, "recording_names", attached)
    monkeypatch.setattr(cleanup.recordings, "list_all", list_all)
    monkeypatch.setattr(cleanup.recordings, "delete", delete_recording)
    monkeypatch.setattr(cleanup.notifications, "delete_old", zero)
    monkeypatch.setattr(cleanup.practice_attempt, "delete_expired", zero)
    monkeypatch.setattr(cleanup.activity, "delete_old", zero)
    monkeypatch.setattr(cleanup.videos_repo, "stale_pending", stale_pending)
    monkeypatch.setattr(cleanup.videos_repo, "delete", delete_entry)
    monkeypatch.setattr(cleanup.guide_videos, "delete", delete_file)
    result = asyncio.run(cleanup.delete_expired(object()))
    assert (result.expired_sessions, result.deleted_recordings, result.unfinished_uploads) == (2, 1, 2)
    assert steps == [
        ("recording", "u/r1"), ("call", "c1"), ("call", "c2"),
        ("file", "v1.mp4"), ("file", "v1-poster-ab.jpg"), ("entry", "v1"),
        ("recording", "u/orphan"),
    ]
