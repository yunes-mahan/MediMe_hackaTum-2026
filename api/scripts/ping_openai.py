"""Check the OpenAI key and the feedback model with one tiny request.

Run from api/:
    uv run python -m scripts.ping_openai
"""
from __future__ import annotations

import asyncio
import sys

from app.services import ai_key
from app.config import get_settings
from app.services.openai_client import get_openai_client


async def main() -> int:
    settings = get_settings()
    if ai_key.missing():
        print("No OpenAI API key: add it under Manage → AI key, or OPENAI_API_KEY in api/.env.")
        return 1
    print(f"Calling model '{settings.openai_model_feedback}'")
    response = await get_openai_client().chat.completions.create(
        model=settings.openai_model_feedback,
        messages=[{"role": "user", "content": "Reply with the single word: ok"}],
        max_completion_tokens=5,
    )
    print("Answer:", response.choices[0].message.content)
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
