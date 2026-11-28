"""Neo4j driver singleton and FastAPI dependency."""
from __future__ import annotations

import logging
from typing import AsyncIterator

from fastapi import Depends
from neo4j import AsyncDriver, AsyncGraphDatabase, AsyncSession

from app.config import Settings, get_settings

logger = logging.getLogger(__name__)

# Aura closes connections that sit idle; without these, the next request on such
# a connection fails with "Connection reset by peer".
DRIVER_OPTIONS = {
    # Idle longer than this: checked with a cheap round trip before use.
    "liveness_check_timeout": 30,
    # Recycled every few minutes so a restarted database is picked up cleanly.
    "max_connection_lifetime": 300,
    # "Label/property does not exist yet" is normal on a fresh database; real
    # warnings (performance, deprecation) still show.
    "notifications_disabled_classifications": ["UNRECOGNIZED"],
}


class Neo4jDriver:
    """Thin wrapper so we can inject and close the driver cleanly."""

    def __init__(self) -> None:
        self._driver: AsyncDriver | None = None

    async def connect(self, settings: Settings) -> None:
        """Open the driver and verify connectivity. Called on app startup."""
        if self._driver is not None:
            return
        self._driver = AsyncGraphDatabase.driver(
            settings.neo4j_uri,
            auth=(settings.neo4j_user, settings.neo4j_password),
            **DRIVER_OPTIONS,
        )
        # Fails fast if the DB is unreachable or credentials are wrong.
        await self._driver.verify_connectivity()
        logger.info("Neo4j driver connected to %s", settings.neo4j_uri)

    async def close(self) -> None:
        """Close the driver. Called on app shutdown."""
        if self._driver is None:
            return
        await self._driver.close()
        self._driver = None
        logger.info("Neo4j driver closed")

    def session(self, database: str) -> AsyncSession:
        """Return a new async session scoped to the given database."""
        if self._driver is None:
            raise RuntimeError("Neo4j driver not initialised")
        return self._driver.session(database=database)


# Module-level singleton. The lifespan handler owns its lifecycle.
neo4j_driver = Neo4jDriver()


async def get_neo4j_session(
    settings: Settings = Depends(get_settings),
) -> AsyncIterator[AsyncSession]:
    """FastAPI dependency: yields a Neo4j async session per request."""
    async with neo4j_driver.session(settings.neo4j_database) as session:
        yield session
