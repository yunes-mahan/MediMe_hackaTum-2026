"""Exchange the server's OpenAI key for a short-lived browser token."""
from __future__ import annotations

import logging
from datetime import datetime, timezone

from fastapi import HTTPException, status

from app.config import Settings
from app.services import ai_key
from app.services.openai_client import base_url, ipv4_client

logger = logging.getLogger(__name__)


def webrtc_url() -> str:
    return f"{base_url()}/realtime/calls"


async def mint_client_secret(settings: Settings, payload: dict) -> tuple[str, datetime]:
    """One token for one Realtime session (voice call or dictation)."""
    key = ai_key.current_key()
    if key is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Voice is not set up yet: an admin adds the OpenAI API key under Manage → AI key.",
        )
    async with ipv4_client() as http:
        resp = await http.post(
            f"{base_url()}/realtime/client_secrets",
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
            json=payload,
        )
    if resp.status_code >= 400:
        # OpenAI's error body stays in our logs; the browser gets a generic message.
        logger.error("Realtime client_secret mint failed: %s %s", resp.status_code, resp.text)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Could not start the voice session. Please try again.",
        )
    data = resp.json()
    return data["value"], datetime.fromtimestamp(data["expires_at"], tz=timezone.utc)
