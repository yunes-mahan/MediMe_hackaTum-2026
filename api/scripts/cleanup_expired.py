"""Run the data cleanup once by hand (the API also runs it every 6 hours).

Run in the api container:  python -m scripts.cleanup_expired
"""
from __future__ import annotations

import asyncio
import logging
import sys

from app.config import get_settings
from app.graph.driver import neo4j_driver
from app.services.cleanup import run_and_record


async def main() -> int:
    """Exit code 1 on failure."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    settings = get_settings()
    await neo4j_driver.connect(settings)
    try:
        async with neo4j_driver.session(settings.neo4j_database) as session:
            try:
                await run_and_record(session, "job")
            except Exception:
                return 1
        return 0
    finally:
        await neo4j_driver.close()


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
