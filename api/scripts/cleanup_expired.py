"""Delete expired interviews and orphaned recordings (the nightly Container Apps job).

Dry run by default (prints what would be deleted); --apply deletes, logs one
line and records the run for Admin → Maintenance.
Run from api/:  uv run python -m scripts.cleanup_expired [--apply]
"""
from __future__ import annotations

import argparse
import asyncio
import logging
import sys

from app.config import get_settings
from app.graph.driver import neo4j_driver
from app.services import recordings
from app.services.history_cleanup import delete_expired, run_and_record


async def main(apply: bool) -> int:
    """Exit code 1 on failure, so the nightly job shows as failed in Azure."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("azure").setLevel(logging.WARNING)
    settings = get_settings()
    await neo4j_driver.connect(settings)
    try:
        async with neo4j_driver.session(settings.neo4j_database) as session:
            if apply:
                try:
                    await run_and_record(session, "job")
                except Exception:
                    return 1
            else:
                r = await delete_expired(session, apply=False)
                print(f"dry run, nothing deleted: would delete {r.expired_sessions} expired interviews, "
                      f"{len(r.orphaned_recordings)} orphaned recordings (use --apply)")
        return 0
    finally:
        await recordings.close()
        await neo4j_driver.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--apply", action="store_true")
    sys.exit(asyncio.run(main(parser.parse_args().apply)))
