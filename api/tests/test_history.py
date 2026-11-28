"""History endpoints: owner-scoped, 404 for anything not visible, recordings deleted with the interview."""
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from app.auth import current_user
from app.graph.driver import get_neo4j_session
from app.main import app
from app.routers import history
from app.schemas.user import UserOut

ANNA = UserOut(id="anna", email="a@x.com", name="Anna", role="user", status="active")
ROW = {"id": "s1", "started_at": datetime.now(timezone.utc), "duration_ms": 60_000, "language": "en",
       "company_name": "Airbus", "role_title": "Data Engineer", "interviewer_name": "Ryan",
       "has_report": False, "has_recording": True, "expires_at": None}


@pytest.fixture
def env(monkeypatch):
    calls = {"owner": [], "deleted_blobs": []}

    async def list_for_user(_s, user_id):
        calls["owner"].append(user_id)
        return [dict(ROW)]

    async def get_for_user(_s, user_id, session_id):
        calls["owner"].append(user_id)
        if session_id != "s1":
            return None
        return {**ROW, "transcript": [{"id": "1", "role": "user", "text": "Hi"}], "feedback_json": None, "recording_blob": "anna/s1"}

    async def delete_for_user(_s, user_id, session_id):
        return (True, "anna/s1") if session_id == "s1" else (False, None)

    async def delete_recording(name):
        calls["deleted_blobs"].append(name)

    monkeypatch.setattr(history.repo, "list_for_user", list_for_user)
    monkeypatch.setattr(history.repo, "get_for_user", get_for_user)
    monkeypatch.setattr(history.repo, "delete_for_user", delete_for_user)
    monkeypatch.setattr(history.recordings, "delete_recording", delete_recording)
    app.dependency_overrides[get_neo4j_session] = lambda: None
    app.dependency_overrides[current_user] = lambda: ANNA
    yield TestClient(app), calls
    app.dependency_overrides.clear()


def test_list_and_detail_are_for_the_signed_in_person(env):
    client, calls = env
    assert client.get("/history").json()[0]["company_name"] == "Airbus"
    detail = client.get("/history/s1").json()
    assert detail["transcript"][0]["text"] == "Hi" and detail["report"] is None
    assert "recording_blob" not in detail  # storage names are not exposed
    assert set(calls["owner"]) == {"anna"}


def test_not_visible_is_404_not_403(env):
    client, _ = env
    assert client.get("/history/someone-elses").status_code == 404
    assert client.delete("/history/someone-elses").status_code == 404


def test_delete_removes_the_recording_too(env):
    client, calls = env
    assert client.delete("/history/s1").status_code == 204
    assert calls["deleted_blobs"] == ["anna/s1"]


@pytest.fixture
def rec_env(env, monkeypatch):
    client, calls = env
    state = {"verify": "ok", "attached": []}

    async def upload_link(name):
        return f"https://storage/{name}?sas"

    async def view_link(name):
        return f"https://storage/{name}?read"

    async def verify(name):
        if state["verify"] == "missing":
            raise history.recordings.RecordingRejected("The upload did not arrive. Please try again.")
        if state["verify"] == "too-large":
            raise history.recordings.RecordingRejected("The recording is larger than 500 MB.")
        return history.recordings.StoredRecording(size=1000, content_type="video/webm")

    async def set_recording(_s, user_id, session_id, *, blob, size, content_type):
        state["attached"].append((user_id, session_id, blob))
        return True

    monkeypatch.setattr(history.recordings, "upload_link", upload_link)
    monkeypatch.setattr(history.recordings, "view_link", view_link)
    monkeypatch.setattr(history.recordings, "verify", verify)
    monkeypatch.setattr(history.repo, "set_recording", set_recording)
    return client, state


def test_upload_link_only_for_own_interview_and_valid_files(rec_env):
    client, _ = rec_env
    ok = client.post("/history/s1/recording/upload-url", json={"size": 1000, "content_type": "video/webm;codecs=vp8"})
    assert ok.status_code == 200 and ok.json()["upload_url"].startswith("https://storage/anna/s1")
    assert ok.json()["headers"]["x-ms-blob-type"] == "BlockBlob"
    assert client.post("/history/other/recording/upload-url", json={"size": 1, "content_type": "video/webm"}).status_code == 404
    too_big = client.post("/history/s1/recording/upload-url", json={"size": 501 * 1024 * 1024, "content_type": "video/webm"})
    assert too_big.status_code == 413
    assert client.post("/history/s1/recording/upload-url", json={"size": 10, "content_type": "video/mp4;codecs=avc1"}).status_code == 200
    assert client.post("/history/s1/recording/upload-url", json={"size": 10, "content_type": "video/quicktime"}).status_code == 415


def test_complete_attaches_only_verified_recordings(rec_env):
    client, state = rec_env
    state["verify"] = "missing"
    assert client.post("/history/s1/recording/complete").status_code == 422
    state["verify"] = "too-large"
    assert client.post("/history/s1/recording/complete").status_code == 422
    assert state["attached"] == []
    state["verify"] = "ok"
    assert client.post("/history/s1/recording/complete").status_code == 200
    assert state["attached"] == [("anna", "s1", "anna/s1")]


def test_view_link_only_with_a_recording(rec_env):
    client, _ = rec_env
    assert client.get("/history/s1/recording/view-url").json()["url"].endswith("?read")
    assert client.get("/history/other/recording/view-url").status_code == 404
