"""Peer feedback endpoints: rules map to the right answers, colleagues see only what they were asked about."""
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from app.auth import current_user
from app.graph.driver import get_neo4j_session
from app.main import app
from app.routers import notifications, peer_feedback
from app.schemas.user import UserOut

BEN = UserOut(id="ben", email="b@x.com", name="Ben", role="user", status="active")
NOW = datetime.now(timezone.utc)
REQUEST = {"id": "r1", "status": "open", "feedback": None, "created_at": NOW, "answered_at": None, "edited_at": None}
INTERVIEW = {"id": "s1", "started_at": NOW, "duration_ms": 60_000, "language": "en", "company_name": "Airbus",
             "role_title": "Data Engineer", "interviewer_name": None, "has_report": False, "has_recording": True,
             "expires_at": None, "transcript": [], "feedback_json": None, "recording_blob": "anna/s1",
             "recording_type": "video/webm"}


class FakeSession:
    async def execute_write(self, fn, *args):
        return await fn(self, *args)


@pytest.fixture
def env(monkeypatch):
    calls = []

    async def create_request(_s, owner, sid, rid):
        if sid != "s1":
            raise peer_feedback.repo.NotFound()
        if rid == "anna":
            raise peer_feedback.repo.Refused("Anna has already been asked.")
        return {"id": "r1", "reviewer_id": rid, "reviewer_name": "X", "status": "open", "created_at": NOW}

    async def my_request(_s, me, sid):
        calls.append(("grant", me, sid))
        return {"owner_id": "anna", "owner_name": "Anna", "request": dict(REQUEST)} if sid == "s1" else None

    async def get_for_user(_s, user_id, sid):
        calls.append(("read interview as", user_id))
        return dict(INTERVIEW) if (user_id, sid) == ("anna", "s1") else None

    async def view_link(name):
        return f"https://storage/{name}?read"

    async def answer(_s, me, sid, rating, feedback):
        calls.append(("answer", me, sid, rating, feedback))
        return {**REQUEST, "status": "answered", "rating": rating, "feedback": feedback, "answered_at": NOW}

    async def decline(_s, me, sid):
        raise peer_feedback.repo.Refused("You have already given feedback on this interview.")

    async def unread_count(_s, me):
        calls.append(("count", me))
        return 3

    monkeypatch.setattr(peer_feedback.repo, "create_request", create_request)
    monkeypatch.setattr(peer_feedback.repo, "my_request", my_request)
    monkeypatch.setattr(peer_feedback.history_repo, "get_for_user", get_for_user)
    monkeypatch.setattr(peer_feedback.recordings, "view_link", view_link)
    monkeypatch.setattr(peer_feedback.repo, "answer", answer)
    monkeypatch.setattr(peer_feedback.repo, "decline", decline)
    monkeypatch.setattr(notifications.repo, "unread_count", unread_count)
    app.dependency_overrides[get_neo4j_session] = lambda: FakeSession()
    app.dependency_overrides[current_user] = lambda: BEN
    yield TestClient(app), calls
    app.dependency_overrides.clear()


def test_people_search_needs_two_characters(env):
    client, _ = env
    assert client.get("/people?q=a").status_code == 422


def test_ask_maps_rules_to_answers(env):
    client, _ = env
    assert client.post("/history/s1/feedback-requests", json={"reviewer_id": "carl"}).status_code == 201
    refused = client.post("/history/s1/feedback-requests", json={"reviewer_id": "anna"})
    assert refused.status_code == 409 and refused.json()["detail"] == "Anna has already been asked."
    assert client.post("/history/other/feedback-requests", json={"reviewer_id": "carl"}).status_code == 404


def test_colleague_sees_the_interview_only_with_a_request(env):
    client, calls = env
    shared = client.get("/shared/s1").json()
    assert shared["owner_name"] == "Anna" and shared["request"]["status"] == "open"
    assert "recording_blob" not in shared
    assert ("grant", "ben", "s1") in calls  # access checked for the signed-in colleague first
    assert client.get("/shared/s2").status_code == 404
    assert client.get("/shared/s1/recording/view-url").json()["url"].endswith("anna/s1?read")
    assert client.get("/shared/s2/recording/view-url").status_code == 404


def test_feedback_needs_stars_and_length(env):
    client, calls = env
    text = "Clear structure, but slow down on the system design part."
    assert client.put("/shared/s1/feedback", json={"rating": 4, "feedback": "   too short        "}).status_code == 422
    assert client.put("/shared/s1/feedback", json={"rating": 4, "feedback": "x" * 5001}).status_code == 422
    assert client.put("/shared/s1/feedback", json={"feedback": text}).status_code == 422
    for stars in (0, 6, 3.5):
        assert client.put("/shared/s1/feedback", json={"rating": stars, "feedback": text}).status_code == 422
    sent = client.put("/shared/s1/feedback", json={"rating": 4, "feedback": f"  {text} "})
    assert sent.status_code == 200 and sent.json()["rating"] == 4
    assert ("answer", "ben", "s1", 4, text) in calls


def test_decline_after_answering_is_refused(env):
    client, _ = env
    assert client.post("/shared/s1/decline").status_code == 409


def test_notifications_are_the_signed_in_persons(env):
    client, calls = env
    assert client.get("/notifications/unread-count").json() == {"unread": 3}
    assert ("count", "ben") in calls
