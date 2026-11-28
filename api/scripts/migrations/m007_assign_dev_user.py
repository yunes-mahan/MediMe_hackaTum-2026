"""Migration 007: records owned by the placeholder "dev-user" now belong to an admin.

Before sign-in existed, everything was stored with created_by / user_id
"dev-user". Sessions are now only shown to their owner, so the existing ones
would disappear. This moves ownership to the given admin account (by email).

Dry run by default (prints counts); --apply writes.
Run from api/:
    uv run python -m scripts.migrations.m007_assign_dev_user --email admin@example.com [--apply]
"""
from __future__ import annotations

import argparse
import asyncio
import sys

from neo4j import AsyncGraphDatabase

from app.config import get_settings

PLACEHOLDER = "dev-user"
PROPERTIES = ("created_by", "user_id")

COUNT = """
MATCH (n) WHERE n[$prop] = $placeholder
RETURN labels(n)[0] AS label, count(*) AS n ORDER BY label
"""

REASSIGN = """
MATCH (n) WHERE n[$prop] = $placeholder
SET n[$prop] = $owner
RETURN count(n) AS changed
"""


async def main(email: str, apply: bool) -> int:
    settings = get_settings()
    driver = AsyncGraphDatabase.driver(settings.neo4j_uri, auth=(settings.neo4j_user, settings.neo4j_password))
    try:
        async with driver.session(database=settings.neo4j_database) as session:
            owner = await (
                await session.run(
                    "MATCH (u:User {role: 'admin'}) WHERE u.email = toLower($email) AND u.status <> 'removed' RETURN u.id AS id",
                    email=email,
                )
            ).single()
            if owner is None:
                print(f"No admin account with email {email}. Create it first (scripts.create_admin).")
                return 1
            total = 0
            for prop in PROPERTIES:
                for row in await (await session.run(COUNT, prop=prop, placeholder=PLACEHOLDER)).data():
                    print(f"{row['label']:12} {prop:10} {row['n']}")
                    total += row["n"]
            print(f"{total} records owned by {PLACEHOLDER!r} -> {email}")
            if not apply:
                print("dry run: nothing written (use --apply)")
                return 0

            async def reassign(tx):
                changed = 0
                for prop in PROPERTIES:
                    record = await (await tx.run(REASSIGN, prop=prop, placeholder=PLACEHOLDER, owner=owner["id"])).single()
                    changed += record["changed"]
                return changed

            print(f"applied: {await session.execute_write(reassign)} records changed")
        return 0
    finally:
        await driver.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--email", required=True, help="Admin account that becomes the owner")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    sys.exit(asyncio.run(main(args.email, args.apply)))
