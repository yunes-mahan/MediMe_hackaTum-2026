"""OpenAI client (API key from Manage or OPENAI_API_KEY, see ai_key; never logged or sent to the browser).

Connections use IPv4 only: in the podman VM the IPv6 (AAAA) lookup for
api.openai.com hangs about 10 seconds before failing, which made every normal
lookup take 15 seconds and the SDK give up at its 5-second connect timeout.
`local_address="0.0.0.0"` makes the transport resolve and connect over IPv4.
"""
from __future__ import annotations

from functools import lru_cache

import httpx
import httpx2
from openai import AsyncOpenAI, DefaultAsyncHttpxClient

from app.config import get_settings

DEFAULT_BASE_URL = "https://api.openai.com/v1"
# Long answers (grading, web research) may take minutes; connecting must not.
TIMEOUT = httpx2.Timeout(300.0, connect=20.0)


def base_url() -> str:
    return (get_settings().openai_base_url or DEFAULT_BASE_URL).rstrip("/")


def ipv4_client(timeout: float = 30.0) -> httpx.AsyncClient:
    """For our own short calls to OpenAI (Realtime tokens, key check)."""
    return httpx.AsyncClient(timeout=httpx.Timeout(timeout, connect=20.0),
                             transport=httpx.AsyncHTTPTransport(local_address="0.0.0.0"))


@lru_cache
def get_openai_client() -> AsyncOpenAI:
    """One client for chat and Responses; rebuilt when the key changes (ai_key)."""
    from app.services import ai_key

    return AsyncOpenAI(
        api_key=ai_key.current_key() or "missing",
        base_url=base_url(),
        timeout=TIMEOUT,
        http_client=DefaultAsyncHttpxClient(
            timeout=TIMEOUT, transport=httpx2.AsyncHTTPTransport(local_address="0.0.0.0")
        ),
    )
