"""Check the connection to the Neo4j database in .env (local or AuraDB).

Verifies: connectivity and credentials, server version/edition, vector search
support, a write + delete round trip, and that setup_schema has been applied.
Exits with status 1 if anything the app needs is missing.

Run from api/:  uv run python -m scripts.check_neo4j
"""
from __future__ import annotations

import asyncio
import sys
import time
from urllib.parse import urlparse

from neo4j import AsyncGraphDatabase
from neo4j.exceptions import AuthError, ServiceUnavailable

from scripts.setup_schema import CONSTRAINTS, INDEXES
from app.config import get_settings


def ok(label: str, detail: str = "") -> None:
    print(f"  OK    {label}{f': {detail}' if detail else ''}")


def fail(label: str, detail: str) -> None:
    print(f"  FAIL  {label}: {detail}")


async def main() -> int:
    settings = get_settings()
    host = urlparse(settings.neo4j_uri).hostname
    print(f"Database: {settings.neo4j_uri.split('://')[0]}://{host} / {settings.neo4j_database}")
    problems = 0

    if settings.neo4j_uri.startswith(("neo4j+s://", "bolt+s://")):
        ok("Encrypted connection (TLS)")
    elif host not in ("localhost", "127.0.0.1"):
        fail("Encrypted connection", "remote database without +s:// in the URI")
        problems += 1

    driver = AsyncGraphDatabase.driver(
        settings.neo4j_uri, auth=(settings.neo4j_user, settings.neo4j_password)
    )
    try:
        start = time.perf_counter()
        await driver.verify_connectivity()
        ok("Connected", f"{(time.perf_counter() - start) * 1000:.0f} ms")
    except AuthError:
        fail("Connect", "wrong user or password")
        return 1
    except ServiceUnavailable as exc:
        fail("Connect", f"database not reachable ({exc})")
        return 1

    async with driver.session(database=settings.neo4j_database) as session:
        info = await (
            await session.run(
                "CALL dbms.components() YIELD name, versions, edition "
                "WHERE name = 'Neo4j Kernel' RETURN versions[0] AS v, edition AS e LIMIT 1"
            )
        ).single()
        ok("Server", f"Neo4j {info['v']} {info['e']}")

        procs = {
            r["name"]
            for r in await (
                await session.run("SHOW PROCEDURES YIELD name WHERE name STARTS WITH 'db.' RETURN name")
            ).data()
        }
        for needed in ("db.create.setNodeVectorProperty", "db.index.vector.queryNodes"):
            if needed in procs:
                ok("Vector search", needed)
            else:
                fail("Vector search", f"{needed} is not available")
                problems += 1

        start = time.perf_counter()
        await session.run("CREATE (:ConnectionCheck {at: datetime()})")
        deleted = await (await session.run("MATCH (n:ConnectionCheck) DELETE n RETURN count(*) AS n")).single()
        ok("Write and delete", f"{deleted['n']} test node, {(time.perf_counter() - start) * 1000:.0f} ms")

        constraints = {r["name"] for r in await (await session.run("SHOW CONSTRAINTS YIELD name RETURN name")).data()}
        missing_c = sorted(set(CONSTRAINTS) - constraints)
        indexes = {
            r["name"]: r["state"]
            for r in await (await session.run("SHOW INDEXES YIELD name, state RETURN name, state")).data()
        }
        missing_i = sorted(set(INDEXES) - set(indexes))
        not_online = sorted(n for n in INDEXES if n in indexes and indexes[n] != "ONLINE")
        if missing_c or missing_i:
            fail("Schema", f"missing {missing_c + missing_i}; run: uv run python -m scripts.setup_schema")
            problems += 1
        elif not_online:
            fail("Schema", f"indexes not online yet: {not_online}")
            problems += 1
        else:
            ok("Schema", f"{len(CONSTRAINTS)} constraints, {len(INDEXES)} indexes online")

        counts = await (
            await session.run(
                "CALL { MATCH (n) RETURN count(n) AS nodes } CALL { MATCH ()-[r]->() RETURN count(r) AS rels } RETURN nodes, rels"
            )
        ).single()
        ok("Size", f"{counts['nodes']} nodes, {counts['rels']} relationships "
                   "(AuraDB Free limit: 200,000 / 400,000)")
    await driver.close()

    print("All checks passed." if problems == 0 else f"{problems} problem(s) found.")
    return 0 if problems == 0 else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
