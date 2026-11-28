"""Every API endpoint needs a sign-in; only the health checks, sign-in and signed file links are open.

Checked by behaviour (each endpoint called without a token), because FastAPI
keeps included routers wrapped and their dependencies are not inspectable.
"""
import re

from fastapi.testclient import TestClient

from app.main import app

# /files: the signed link is the permission (tests/test_file_store.py).
OPEN = {"/health", "/ready", "/files/{area}/{name}", "/auth/register", "/auth/login", "/auth/logout"}


def test_every_endpoint_rejects_requests_without_a_token():
    client = TestClient(app)  # no lifespan: the sign-in check fails before any database access
    paths = app.openapi()["paths"]
    checked = []
    for path, methods in paths.items():
        if path in OPEN:
            continue
        url = re.sub(r"\{[^}]+\}", "x", path)  # dummy path parameters
        for method in methods:
            assert client.request(method.upper(), url).status_code == 401, f"{method.upper()} {path}"
            checked.append(f"{method.upper()} {path}")
    assert len(checked) > 20, checked


def test_health_checks_stay_open():
    client = TestClient(app)
    assert client.get("/health").status_code == 200
