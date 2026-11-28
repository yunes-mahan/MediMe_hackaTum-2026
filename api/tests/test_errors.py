"""Unexpected errors: readable 500 with CORS headers, no internals."""
from fastapi.testclient import TestClient

from app.graph.driver import get_neo4j_session
from app.main import app

ORIGIN = "http://localhost:3000"


class BrokenSession:
    async def run(self, *_args, **_kwargs):
        raise RuntimeError("bolt://internal-host password=hunter2 exploded")


def test_crash_is_a_readable_500_with_cors_headers(caplog):
    app.dependency_overrides[get_neo4j_session] = lambda: BrokenSession()
    try:
        r = TestClient(app).get("/ready", headers={"Origin": ORIGIN})
    finally:
        app.dependency_overrides.clear()
    assert r.status_code == 500
    assert r.json() == {"detail": "Something went wrong. Please try again."}
    assert r.headers["access-control-allow-origin"] == ORIGIN
    assert "hunter2" not in r.text
    assert "exploded" in caplog.text and "GET /ready" in caplog.text  # details only in the log


def test_http_errors_are_unchanged():
    r = TestClient(app).get("/does-not-exist", headers={"Origin": ORIGIN})
    assert r.status_code == 404 and r.headers["access-control-allow-origin"] == ORIGIN
