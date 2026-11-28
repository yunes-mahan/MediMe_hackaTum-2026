"""Account queries against a local Neo4j: create, sign-in data, password versions, roles."""
import uuid

from app.graph.repositories import user as repo
from app.services import passwords


def test_account_lifecycle(with_session):
    tag = uuid.uuid4().hex[:8]
    email = f"it-{tag}@test.local"

    async def body(session):
        user_id = f"it-{tag}"
        try:
            created = await repo.create(
                session, user_id=user_id, email=email.upper(), name="IT", role="tutor",
                password_hash=passwords.hash_password("integration-pw-1"), password_must_change=True,
            )
            assert created is not None and created.role in ("tutor", "admin") and created.email == email
            assert created.password_must_change
            dup = await repo.create(
                session, user_id=f"{user_id}-2", email=email, name="Dup", role="student",
                password_hash="x", password_must_change=False,
            )
            assert dup is None  # email taken

            cred = await repo.credentials(session, email)
            assert cred["id"] == user_id and cred["password_version"] == 1
            assert passwords.verify_password("integration-pw-1", cred["password_hash"])

            user, version = await repo.get_for_session(session, user_id)
            assert user.id == user_id and version == 1

            assert await repo.set_password(session, user_id, passwords.hash_password("new-pw-123"), must_change=False) == 2
            user, version = await repo.get_for_session(session, user_id)
            assert version == 2 and not user.password_must_change

            assert (await repo.set_role(session, user_id, "student")).role == "student"
            assert (await repo.mark_signed_in(session, user_id)).last_sign_in is not None
            assert any(u.id == user_id for u in await repo.list_all(session))
        finally:
            await session.run("MATCH (u:User) WHERE u.email = $email DETACH DELETE u", email=email)

    with_session(body)
