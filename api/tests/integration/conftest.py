"""Tests against a real, LOCAL Neo4j. Off by default.

Run with a throwaway local database (Neo4j Desktop), never Aura:
    TEST_NEO4J_URI=neo4j://127.0.0.1:7687 TEST_NEO4J_PASSWORD=... uv run pytest tests/integration
Everything a test creates carries a unique company name and is deleted afterwards.
"""
import asyncio
import os

import pytest

URI = os.environ.get("TEST_NEO4J_URI", "")


def pytest_collection_modifyitems(config, items):
    if not URI:
        skip = pytest.mark.skip(reason="set TEST_NEO4J_URI to a local Neo4j to run")
        for item in items:
            if "integration" in str(item.fspath):
                item.add_marker(skip)


@pytest.fixture
def with_session():
    """Runs `fn(session)` (async) on a fresh driver; no async test plugin needed."""
    if "127.0.0.1" not in URI and "localhost" not in URI:
        pytest.fail("Integration tests run only against a local Neo4j (127.0.0.1 / localhost)")
    from neo4j import AsyncGraphDatabase

    def run(fn):
        async def main():
            driver = AsyncGraphDatabase.driver(
                URI, auth=(os.environ.get("TEST_NEO4J_USER", "neo4j"), os.environ["TEST_NEO4J_PASSWORD"])
            )
            try:
                async with driver.session(database=os.environ.get("TEST_NEO4J_DATABASE", "neo4j")) as session:
                    return await fn(session)
            finally:
                await driver.close()

        return asyncio.run(main())

    return run
