"""Quick smoke test: send one request to Azure OpenAI and print the reply."""
import asyncio
import sys
from pathlib import Path

# Allow running from the api/ folder without installing as a package.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import get_settings
from app.services.azure_openai import get_azure_openai_client


async def main() -> None:
    settings = get_settings()
    client = get_azure_openai_client()
    print(
        f"Calling deployment '{settings.azure_openai_feedback_deployment}' "
        f"at {settings.azure_openai_endpoint}"
    )

    response = await client.chat.completions.create(
        model=settings.azure_openai_feedback_deployment,
        messages=[
            {"role": "system", "content": "You are a terse assistant."},
            {"role": "user", "content": "Say exactly: 'Azure OpenAI connection OK'"},
        ],
        max_completion_tokens=20,
    )
    print("Response:", response.choices[0].message.content)
    print("Usage:", response.usage)


if __name__ == "__main__":
    asyncio.run(main())
