"""Interview tip videos: streamable check, cacheable preview links, admin-only upload with consent."""
import struct
from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.auth import current_user
from app.graph.driver import get_neo4j_session
from app.main import app
from app.routers import videos as router
from app.schemas.user import UserOut
from app.services import guide_videos

PLACEHOLDER = Path(__file__).resolve().parents[2] / "seed-media/videos/interview-tip-video-1.mp4"


def box(kind: bytes, payload: bytes = b"") -> bytes:
    return struct.pack(">I4s", 8 + len(payload), kind) + payload


def test_index_first_streams_index_last_does_not():
    fast = box(b"ftyp", b"isom") + box(b"moov", b"x" * 20) + box(b"mdat", b"y" * 50)
    slow = box(b"ftyp", b"isom") + box(b"mdat", b"y" * 50) + box(b"moov", b"x" * 20)
    fragmented = box(b"ftyp", b"isom") + box(b"free") + box(b"moof", b"z")
    assert guide_videos.streamable_mp4(fast, len(fast))
    assert guide_videos.streamable_mp4(fragmented, len(fragmented))
    assert not guide_videos.streamable_mp4(slow, len(slow))
    assert not guide_videos.streamable_mp4(b"\x00\x00\x00\x14qt  " + b"\0" * 20, 28)  # not MP4 first
    assert not guide_videos.streamable_mp4(b"GIF89a....", 10)


@pytest.mark.skipif(not PLACEHOLDER.exists(), reason="placeholder video is local only (git-ignored)")
def test_placeholder_video_is_streamable():
    data = PLACEHOLDER.read_bytes()
    assert guide_videos.streamable_mp4(data[: 64 * 1024], len(data))


def test_preview_links_are_stable_within_the_hour():
    a = guide_videos._hour_window(datetime(2026, 11, 9, 14, 3, tzinfo=timezone.utc))
    b = guide_videos._hour_window(datetime(2026, 11, 9, 14, 58, tzinfo=timezone.utc))
    c = guide_videos._hour_window(datetime(2026, 11, 9, 15, 1, tzinfo=timezone.utc))
    assert a == b != c
    assert a[1] > datetime(2026, 11, 9, 15, 59, tzinfo=timezone.utc)  # still valid at the end of the hour


ADMIN = UserOut(id="a", email="a@x.com", name="Ada", role="admin", status="active")
USER = UserOut(id="u", email="u@x.com", name="Uli", role="user", status="active")
NEW_VIDEO = {
    "title": "Breaking bad news, part 1", "duration_s": 5.2, "width": 960, "height": 540,
    "size_bytes": 497661, "content_type": "video/mp4", "poster_type": "image/jpeg", "consent": True,
}


@pytest.fixture
def api(monkeypatch):
    store = {}

    async def create_pending(_s, *, video_id, **props):
        store[video_id] = {"id": video_id, "status": "pending", **props}

    async def get(_s, video_id, ready_only=True):
        row = store.get(video_id)
        return None if row is None or (ready_only and row["status"] != "ready") else {**row, "uploaded_by": "Ada", "created_at": None}

    async def mark_ready(_s, video_id):
        store[video_id]["status"] = "ready"

    async def delete(_s, video_id):
        return store.pop(video_id, None)

    async def link(name, *a, **k):
        return f"https://blob/{name}?sas"

    deleted = []

    async def delete_blob(name):
        deleted.append(name)

    monkeypatch.setattr(router.repo, "create_pending", create_pending)
    monkeypatch.setattr(router.repo, "get", get)
    monkeypatch.setattr(router.repo, "mark_ready", mark_ready)
    monkeypatch.setattr(router.repo, "delete", delete)
    for name in ("upload_link", "play_link", "poster_link"):
        monkeypatch.setattr(router.guide_videos, name, link)
    monkeypatch.setattr(router.guide_videos, "delete", delete_blob)
    who = {"user": ADMIN}
    app.dependency_overrides[get_neo4j_session] = lambda: None
    app.dependency_overrides[current_user] = lambda: who["user"]
    yield TestClient(app), who, store, deleted, monkeypatch
    app.dependency_overrides.clear()


def test_upload_flow_and_play(api):
    c, _, store, _, monkeypatch = api

    async def ok(_name):
        return None

    monkeypatch.setattr(router.guide_videos, "verify_video", ok)
    monkeypatch.setattr(router.guide_videos, "verify_poster", ok)
    created = c.post("/admin/videos", json=NEW_VIDEO).json()
    assert created["video"]["headers"] == {"Content-Type": "video/mp4"}
    assert created["poster"]["url"].startswith(f"https://blob/{created['id']}-poster-")
    assert c.post(f"/videos/{created['id']}/play").status_code == 404  # not confirmed yet: hidden
    assert c.post(f"/admin/videos/{created['id']}/complete").status_code == 200
    assert c.post(f"/videos/{created['id']}/play").json()["url"] == f"https://blob/{created['id']}.mp4?sas"


def test_rejected_upload_is_removed(api):
    c, _, store, deleted, monkeypatch = api

    async def bad(_name):
        raise guide_videos.VideoRejected("This video cannot start playing before it is fully loaded.")

    monkeypatch.setattr(router.guide_videos, "verify_video", bad)
    created = c.post("/admin/videos", json=NEW_VIDEO).json()
    r = c.post(f"/admin/videos/{created['id']}/complete")
    assert r.status_code == 422 and "fully loaded" in r.json()["detail"]
    assert created["id"] not in store and len(deleted) == 2


def test_consent_and_admin_rules(api):
    c, who, _, _, _ = api
    assert c.post("/admin/videos", json={**NEW_VIDEO, "consent": False}).status_code == 422
    assert c.post("/admin/videos", json={**NEW_VIDEO, "content_type": "video/quicktime"}).status_code == 422
    assert c.post("/admin/videos", json={**NEW_VIDEO, "company": "Nowhere"}).status_code == 422  # no such field
    who["user"] = USER
    assert c.post("/admin/videos", json=NEW_VIDEO).status_code == 403
    assert c.delete("/admin/videos/x").status_code == 403


def test_database_dates_become_python_datetimes():
    import neo4j.time

    from app.graph.repositories.videos import _native
    from app.schemas.videos import VideoAdminOut

    row = _native({"id": "x", "title": "t", "duration_s": 5.0, "width": 960, "height": 540, "size_bytes": 1,
                   "created_at": neo4j.time.DateTime(2026, 11, 9, 12, 0, 0)})
    assert VideoAdminOut(**row, poster_url="u").created_at.year == 2026


@pytest.mark.parametrize(("url", "expected"), [
    ("https://www.youtube.com/watch?v=S4wWClQhZaA", "S4wWClQhZaA"),
    ("https://youtu.be/S4wWClQhZaA?t=30", "S4wWClQhZaA"),
    ("https://m.youtube.com/watch?v=S4wWClQhZaA&list=x", "S4wWClQhZaA"),
    ("https://www.youtube.com/shorts/S4wWClQhZaA", "S4wWClQhZaA"),
    ("https://www.youtube-nocookie.com/embed/S4wWClQhZaA", "S4wWClQhZaA"),
    ("https://vimeo.com/12345", None),
    ("https://youtube.com.evil.example/watch?v=S4wWClQhZaA", None),
    ("https://www.youtube.com/watch?v=short", None),
    ("not a link", None),
])
def test_youtube_links(url, expected):
    assert guide_videos.youtube_id(url) == expected


def test_add_youtube_and_feature(api, monkeypatch):
    c, who, store, _, _ = api

    async def create_youtube(_s, *, video_id, **props):
        store[video_id] = {"id": video_id, "status": "ready", "source": "youtube", "duration_s": 0, "width": 16,
                           "height": 9, "poster_blob": None, "video_blob": None, **props}

    async def set_featured(_s, video_id, featured):
        if video_id not in store:
            return False
        for row in store.values():
            row["featured"] = False
        store[video_id]["featured"] = featured
        return True

    monkeypatch.setattr(router.repo, "create_youtube", create_youtube)
    monkeypatch.setattr(router.repo, "set_featured", set_featured)
    r = c.post("/admin/videos/youtube", json={"url": "https://youtu.be/S4wWClQhZaA", "title": "Patient-centred"})
    assert r.status_code == 201 and r.json()["youtube_id"] == "S4wWClQhZaA"
    assert r.json()["poster_url"] == "https://i.ytimg.com/vi/S4wWClQhZaA/hqdefault.jpg"
    vid = r.json()["id"]
    assert c.post(f"/videos/{vid}/play").json()["url"].startswith("https://www.youtube-nocookie.com/embed/S4wWClQhZaA")
    assert c.post(f"/admin/videos/{vid}/featured", json={"featured": True}).json()["featured"] is True
    assert c.post("/admin/videos/youtube", json={"url": "https://vimeo.com/1", "title": "X"}).status_code == 422
    who["user"] = USER
    assert c.post("/admin/videos/youtube", json={"url": "https://youtu.be/S4wWClQhZaA", "title": "X"}).status_code == 403
