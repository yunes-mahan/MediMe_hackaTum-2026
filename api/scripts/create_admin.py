"""Create an admin account from the command line (or make an existing account admin).

Usually not needed: the first account registered in the app becomes admin.
The password is asked for and never shown or logged.

Run from api/ (or in the container: podman compose exec api python -m scripts.create_admin ...):
    uv run python -m scripts.create_admin --name "Ada Admin" --email ada@example.com
"""
from __future__ import annotations

import argparse
import asyncio
import getpass
import sys
import uuid

from app.config import get_settings
from app.graph.driver import neo4j_driver
from app.graph.repositories import user as user_repo
from app.services import passwords


async def main(name: str, email: str, password: str | None) -> int:
    email = email.strip().lower()
    settings = get_settings()
    await neo4j_driver.connect(settings)
    try:
        async with neo4j_driver.session(settings.neo4j_database) as session:
            existing = await user_repo.get_by_email(session, email)
            if existing:
                await user_repo.set_role(session, existing.id, "admin")
                print(f"{email} is now admin.")
                return 0
            if password is None:
                password = getpass.getpass("Password (10+ characters): ")
            if len(password) < passwords.MIN_PASSWORD_LENGTH:
                print("The password needs at least 10 characters.")
                return 1
            await user_repo.create(
                session, user_id=str(uuid.uuid4()), email=email, name=name, role="admin",
                password_hash=passwords.hash_password(password), password_must_change=False,
            )
            print(f"Admin account {email} created.")
            return 0
    finally:
        await neo4j_driver.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--name", required=True)
    parser.add_argument("--email", required=True)
    args = parser.parse_args()
    sys.exit(asyncio.run(main(args.name.strip(), args.email, None)))
