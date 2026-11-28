"""Meaning fingerprints (embeddings) for duplicate detection.

Texts with similar meaning get vectors that are close together, across
languages. Stored on Question.embedding and searched via the vector index.
"""
from __future__ import annotations

from openai import AsyncAzureOpenAI

from app.config import get_settings

# Reduced from the model's native 3072: a third of the storage and faster
# search, for a small loss in quality. Changing it requires re-embedding
# every question and recreating the vector index.
DIMENSIONS = 1024
_BATCH = 100


def embedding_model() -> str:
    """Stored next to each vector so a model change can be detected and re-run."""
    return f"{get_settings().azure_openai_embedding_deployment}@{DIMENSIONS}"


async def embed(client: AsyncAzureOpenAI, texts: list[str]) -> list[list[float]]:
    """One vector per text, in input order."""
    vectors: list[list[float]] = []
    for start in range(0, len(texts), _BATCH):
        batch = texts[start : start + _BATCH]
        response = await client.embeddings.create(
            model=get_settings().azure_openai_embedding_deployment,
            input=batch,
            dimensions=DIMENSIONS,
        )
        vectors.extend(item.embedding for item in sorted(response.data, key=lambda d: d.index))
    return vectors


def question_text_for_embedding(
    text: str, image_description: str | None = None, code: str | None = None
) -> str:
    """Two questions with the same words but a different chart or code are different questions."""
    parts = [text]
    if image_description:
        parts.append(f"Image: {image_description}")
    if code:
        parts.append(f"Code:\n{code}")
    return "\n".join(parts)
