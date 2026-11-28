"""Azure OpenAI client with managed-identity-first auth.

Prefers DefaultAzureCredential (works via `az login` locally and via
assigned managed identity in Azure). Falls back to an API key if one
is set in env — useful for CI or constrained environments.
"""
from __future__ import annotations

import logging
from functools import lru_cache

from azure.identity import DefaultAzureCredential, get_bearer_token_provider
import asyncio

from openai import AsyncAzureOpenAI, AsyncOpenAI

from app.config import Settings, get_settings

logger = logging.getLogger(__name__)


@lru_cache
def get_azure_openai_client() -> AsyncAzureOpenAI:
    """Return a singleton AsyncAzureOpenAI client.

    Auth order:
    1. Managed identity via DefaultAzureCredential (preferred, no secrets)
    2. API key via AZURE_OPENAI_API_KEY env var (fallback)
    """
    settings: Settings = get_settings()

    if settings.azure_openai_api_key:
        logger.info("Azure OpenAI: authenticating with API key (fallback mode)")
        return AsyncAzureOpenAI(
            azure_endpoint=settings.azure_openai_endpoint,
            api_version=settings.azure_openai_api_version,
            api_key=settings.azure_openai_api_key,
        )

    logger.info("Azure OpenAI: authenticating with managed identity")
    token_provider = get_bearer_token_provider(
        DefaultAzureCredential(),
        "https://cognitiveservices.azure.com/.default",
    )
    return AsyncAzureOpenAI(
        azure_endpoint=settings.azure_openai_endpoint,
        api_version=settings.azure_openai_api_version,
        azure_ad_token_provider=token_provider,
    )


_v1_token_provider = None


async def get_openai_v1_client() -> AsyncOpenAI:
    """Client for the Azure OpenAI v1 endpoint (Responses API, built-in tools).

    Built per use with a fresh Entra ID token: callers are infrequent background
    jobs, and a long-lived client would outlive its ~1h token.
    """
    global _v1_token_provider
    settings: Settings = get_settings()
    base_url = settings.azure_openai_endpoint.rstrip("/") + "/openai/v1/"
    if settings.azure_openai_api_key:
        return AsyncOpenAI(base_url=base_url, api_key=settings.azure_openai_api_key)
    if _v1_token_provider is None:
        _v1_token_provider = get_bearer_token_provider(
            DefaultAzureCredential(), "https://cognitiveservices.azure.com/.default"
        )
    # The provider is synchronous and may do network I/O on refresh.
    token = await asyncio.to_thread(_v1_token_provider)
    return AsyncOpenAI(base_url=base_url, api_key=token)
