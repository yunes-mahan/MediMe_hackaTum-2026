"""Migration 009: account permissions instead of the admin/user role.

admin -> every permission for all companies; user -> none. Nobody gains or loses
access. Accounts that already have permissions are left alone.

Dry run by default: prints what would change. Writes only with --apply.
Run from api/:  uv run python -m scripts.migrations.m009_permissions [--apply]
"""
from __future__ import annotations

import argparse
import asyncio

from neo4j import AsyncGraphDatabase

from app.config import get_settings
from app.schemas.user import ALL_PERMISSIONS

TODO = """
MATCH (u:User) WHERE u.permissions IS NULL AND u.status <> 'removed'
RETURN u.id AS id, u.name AS name, u.role AS role, u.status AS status ORDER BY name
"""

SET = """
UNWIND $rows AS row
MATCH (u:User {id: row.id}) WHERE u.permissions IS NULL
SET u.permissions = row.permissions
"""


async def main(apply: bool) -> None:
    settings = get_settings()
    driver = AsyncGraphDatabase.driver(settings.neo4j_uri, auth=(settings.neo4j_user, settings.neo4j_password))
    print(f"{'APPLY' if apply else 'DRY RUN'} on {settings.neo4j_uri}")
    async with driver.session(database=settings.neo4j_database) as session:
        accounts = await (await session.run(TODO)).data()
        rows = [
            {"id": a["id"], "permissions": list(ALL_PERMISSIONS) if a["role"] == "admin" else []}
            for a in accounts
        ]
        for a, row in zip(accounts, rows):
            print(f"{(a['name'] or '(no name)'):30} {a['role']:6} {a['status']:9} -> {', '.join(row['permissions']) or 'none'}")
        if apply:
            await session.run(SET, rows=rows)
        print(f"{len(rows)} account(s)" + ("" if apply else "  (dry run: nothing written, use --apply)"))
    await driver.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--apply", action="store_true", help="write the changes (default: dry run)")
    asyncio.run(main(parser.parse_args().apply))
