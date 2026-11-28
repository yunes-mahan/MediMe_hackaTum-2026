"""Local file storage: signed links for one file, one direction, limited time."""
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config import Settings
from app.main import app
from app.services import file_store

VIDEO = "0b7f4c1e-2a4d-4c8e-9f00-1234567890ab.mp4"
POSTER = "0b7f4c1e-2a4d-4c8e-9f00-1234567890ab-poster-0a1b2c3d.jpg"


def _path_and_query(url: str) -> tuple[str, dict]:
    parsed = urlparse(url)
    return parsed.path, {k: v[0] for k, v in parse_qs(parsed.query).items()}


def _soon() -> datetime:
    return datetime.now(timezone.utc) + timedelta(minutes=5)


def test_upload_then_read_with_range():
    client = TestClient(app)
    body = b"\x00\x00\x00\x18ftypmp42" + b"x" * 1000
    path, q = _path_and_query(file_store.signed_link("guide-videos", VIDEO, "w", _soon()))
    assert client.put(path, params=q, content=body, headers={"Content-Type": "video/mp4"}).status_code == 201
    path, q = _path_and_query(file_store.signed_link("guide-videos", VIDEO, "r", _soon()))
    full = client.get(path, params=q)
    assert full.status_code == 200 and full.content == body and full.headers["content-type"] == "video/mp4"
    part = client.get(path, params=q, headers={"Range": "bytes=0-9"})
    assert part.status_code == 206 and part.content == body[:10]


def test_read_link_cannot_write_and_write_link_cannot_read():
    client = TestClient(app)
    path, q = _path_and_query(file_store.signed_link("guide-videos", POSTER, "r", _soon()))
    assert client.put(path, params=q, content=b"x").status_code == 403
    path, q = _path_and_query(file_store.signed_link("guide-videos", POSTER, "w", _soon()))
    assert client.get(path, params=q).status_code == 403


def test_expired_or_altered_links_are_refused():
    client = TestClient(app)
    past = datetime.now(timezone.utc) - timedelta(seconds=5)
    path, q = _path_and_query(file_store.signed_link("guide-videos", VIDEO, "r", past))
    assert client.get(path, params=q).status_code == 403
    path, q = _path_and_query(file_store.signed_link("guide-videos", VIDEO, "r", _soon()))
    assert client.get(path, params={**q, "exp": str(int(q["exp"]) + 3600)}).status_code == 403
    other = path.replace(VIDEO, VIDEO.replace("0b7f", "1b7f"))
    assert client.get(other, params=q).status_code == 403


def test_names_this_app_never_creates_are_refused():
    for area, name in [
        ("guide-videos", "../etc/passwd"),
        ("guide-videos", "a/b/c"),
        ("recordings", VIDEO),
        ("guide-videos", "video.exe"),
        ("elsewhere", VIDEO),
    ]:
        with pytest.raises(file_store.FileNotFound):
            file_store.path(area, name)
        assert not file_store.link_valid(area, name, "r", 2_000_000_000, "0" * 64)


def test_upload_larger_than_allowed_is_refused(monkeypatch):
    monkeypatch.setitem(file_store.MAX_UPLOAD_BYTES, "guide-videos", 10)
    client = TestClient(app)
    path, q = _path_and_query(file_store.signed_link("guide-videos", POSTER, "w", _soon()))
    assert client.put(path, params=q, content=b"x" * 11).status_code == 413
    with pytest.raises(file_store.FileNotFound):
        import asyncio

        asyncio.run(file_store.stat("guide-videos", POSTER))


def test_missing_file_link_secret_is_named(monkeypatch):
    monkeypatch.delenv("FILE_LINK_SECRET")
    with pytest.raises(ValidationError, match="file_link_secret"):
        Settings(_env_file=None)

