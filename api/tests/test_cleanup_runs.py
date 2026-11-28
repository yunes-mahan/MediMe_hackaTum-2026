"""Cleanup runs: every applied run is logged and recorded, also when it fails; admin sees overdue."""
import asyncio
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.auth import current_user
from app.schemas.user import UserOut
from app.graph.driver import get_neo4j_session
from app.main import app
from app.routers import maintenance_admin
from app.services import history_cleanup
from app.services.history_cleanup import CleanupResult


@pytest.fixture
def recorded(monkeypatch):
    runs = []

    async def record(_s, run):
        runs.append(run)

    monkeypatch.setattr(history_cleanup.maintenance, "record_cleanup_run", record)
    return runs


def test_successful_run_is_recorded_with_counts(monkeypatch, recorded, caplog):
    async def delete_expired(_s):
        return CleanupResult(expired_sessions=2, deleted_recordings=["a"], orphaned_recordings=["b"], old_notifications=3)

    monkeypatch.setattr(history_cleanup, "delete_expired", delete_expired)
    with caplog.at_level("INFO"):
        asyncio.run(history_cleanup.run_and_record(object(), "job"))
    (run,) = recorded
    assert (run["source"], run["status"], run["expired_sessions"], run["deleted_recordings"],
            run["orphaned_recordings"], run["old_notifications"], run["error"]) == ("job", "ok", 2, 1, 1, 3, None)
    assert "Cleanup (job): deleted 2 expired interviews (1 recordings)" in caplog.text


def test_empty_run_says_nothing_to_delete(monkeypatch, recorded, caplog):
    async def delete_expired(_s):
        return CleanupResult()

    monkeypatch.setattr(history_cleanup, "delete_expired", delete_expired)
    with caplog.at_level("INFO"):
        asyncio.run(history_cleanup.run_and_record(object(), "api"))
    assert recorded[0]["status"] == "ok" and "nothing to delete" in caplog.text


def test_failed_run_is_recorded_and_raised(monkeypatch, recorded):
    async def delete_expired(_s):
        raise ConnectionError("database unreachable")

    monkeypatch.setattr(history_cleanup, "delete_expired", delete_expired)
    with pytest.raises(ConnectionError):
        asyncio.run(history_cleanup.run_and_record(object(), "job"))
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
        id="a", email="a@x.com", name="Ada", role="user", status="active", permissions=["maintenance"]
    )
    try:
        body = TestClient(app).get("/admin/maintenance/cleanup").json()
    finally:
        app.dependency_overrides.clear()
    assert body["overdue"] is overdue and len(body["runs"]) == (0 if last is None else 1)


def test_unfinished_video_uploads_are_removed(monkeypatch):
    """A tip video whose upload was never confirmed: files first, then the entry."""
    steps = []

    class Session:
        async def run(self, _query, **_params):
            class Result:
                async def data(self):
                    return []

            return Result()

    async def no_old_notifications(_s):
        return 0

    async def no_recordings():
        return []

    async def stale_pending(_s, older_than):
        return [{"id": "v1", "video_blob": "v1.mp4", "poster_blob": "v1-poster-ab.jpg"}]

    async def delete_blob(name):
        steps.append(("file", name))

    async def delete_entry(_s, video_id):
        steps.append(("entry", video_id))

    monkeypatch.setattr(history_cleanup.peer_feedback, "delete_old_notifications", no_old_notifications)
    monkeypatch.setattr(history_cleanup.activity, "delete_old", no_old_notifications)
    monkeypatch.setattr(history_cleanup.recordings, "list_recordings", no_recordings)
    monkeypatch.setattr(history_cleanup.videos_repo, "stale_pending", stale_pending)
    monkeypatch.setattr(history_cleanup.videos_repo, "delete", delete_entry)
    monkeypatch.setattr(history_cleanup.guide_videos, "delete", delete_blob)
    result = asyncio.run(history_cleanup.delete_expired(Session()))
    assert result.orphaned_recordings == ["v1.mp4"]
    assert steps == [("file", "v1.mp4"), ("file", "v1-poster-ab.jpg"), ("entry", "v1")]
