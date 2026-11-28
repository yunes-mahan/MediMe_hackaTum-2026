"""Create the first admin account (or another admin) and send the invitation.

Same flow as "Add account" on the admin page: the account is created in the
Entra External ID tenant without a usable password, saved as admin, and the
person gets an invitation email to set their own password. Idempotent: an
email that already has an app account is left unchanged.

Run from api/:
    uv run python -m scripts.create_admin --name "Ada Admin" --email ada@example.com
"""
from __future__ import annotations

import argparse
import asyncio
import sys

from app.config import get_settings
from app.graph.driver import neo4j_driver
from app.graph.repositories import user as user_repo
from app.services import accounts_graph, invitations
from app.schemas.user import ALL_PERMISSIONS, PermissionsIn


async def main(name: str, email: str) -> int:
    email = email.strip().lower()
    settings = get_settings()
    await neo4j_driver.connect(settings)
    try:
        async with neo4j_driver.session(settings.neo4j_database) as session:
            existing = await user_repo.get_by_email(session, email)
            if existing:
                print(f"An app account for {email} already exists ({existing.status}, permissions: {", ".join(existing.permissions) or "none"}). Nothing changed.")
                return 0
            account = await accounts_graph.find_by_email(email)
            if account:
                print(f"Using the existing sign-in account for {email}.")
            else:
                account = await accounts_graph.create_account(email, name)
                print(f"Created the sign-in account for {email}.")
            await user_repo.create(
                session, user_id=account.id, email=email, name=name,
                grants=PermissionsIn(permissions=list(ALL_PERMISSIONS)), invited_by=None,
            )
            print("Saved with every permission.")
        await invitations.send_invitation(email, name)
        print(f"Invitation sent to {email} (check the spam folder).")
        return 0
    finally:
        await accounts_graph.close()
        await neo4j_driver.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--name", required=True)
    parser.add_argument("--email", required=True)
    args = parser.parse_args()
    sys.exit(asyncio.run(main(args.name.strip(), args.email)))
