"""App accounts: role, permissions, status and the password hash.

The hash is read only by `credentials` and never returned with an account."""
from __future__ import annotations

from neo4j import AsyncSession

from app.schemas.user import DEFAULT_RETENTION_DAYS, PermissionsIn, RetentionDays, Role, Status, UserOut

# keep_days: 30 or 90, 0 = until deleted; missing = the default (30). Stored this
# way so "not set yet" can never be mistaken for "keep forever".
_FIELDS = """
u.id AS id, u.email AS email, u.name AS name, u.role AS role, u.status AS status,
u.invited_by AS invited_by, u.invited_at AS invited_at, u.last_sign_in AS last_sign_in,
u.keep_days AS keep_days, u.permissions AS permissions,
coalesce(u.password_must_change, false) AS password_must_change
"""
# Every query ends with this.
_RETURN = "WITH u RETURN " + _FIELDS



def _out(record) -> UserOut | None:
    if record is None:
        return None
    data = dict(record)
    keep_days = data.pop("keep_days")
    data["retention_days"] = DEFAULT_RETENTION_DAYS if keep_days is None else (keep_days or None)
    for key in ("invited_at", "last_sign_in"):
        if data[key] is not None:
            data[key] = data[key].to_native()
    return UserOut(**data)


async def get(session: AsyncSession, user_id: str) -> UserOut | None:
    result = await session.run(f"MATCH (u:User {{id: $id}}) {_RETURN}", id=user_id)
    return _out(await result.single())


async def get_by_email(session: AsyncSession, email: str) -> UserOut | None:
    result = await session.run(
        f"MATCH (u:User) WHERE u.email = toLower($email) {_RETURN}", email=email
    )
    return _out(await result.single())


async def create(
    session: AsyncSession,
    *,
    user_id: str,
    email: str,
    name: str,
    role: Role,
    password_hash: str,
    password_must_change: bool,
    grants: PermissionsIn | None = None,
    invited_by: str | None = None,
    first_becomes_admin: bool = False,
) -> UserOut | None:
    """A new active account; None if the email is taken. With first_becomes_admin,
    the first account of the database is created as admin whatever role was asked."""
    result = await session.run(
        f"""
        OPTIONAL MATCH (other:User) WHERE other.status <> 'removed' AND other.password_hash IS NOT NULL
        WITH count(other) AS existing
        WHERE NOT EXISTS {{ MATCH (taken:User) WHERE taken.email = toLower($email) }}
        CREATE (u:User {{
            id: $id, email: toLower($email), name: $name, status: 'active',
            role: CASE WHEN $first_admin AND existing = 0 THEN 'admin' ELSE $role END,
            password_hash: $hash, password_version: 1, password_must_change: $must_change,
            invited_by: $invited_by, invited_at: datetime(), permissions: []
        }})
        {_RETURN}""",
        id=user_id, email=email, name=name, role=role, hash=password_hash, must_change=password_must_change,
        invited_by=invited_by, first_admin=first_becomes_admin,
    )
    user = _out(await result.single())
    if user is not None and grants is not None and grants.permissions:
        user = await set_permissions(session, user_id, grants)
    return user


async def credentials(session: AsyncSession, email: str) -> dict | None:
    """id, status, password hash and version for signing in (never sent anywhere)."""
    result = await session.run(
        """MATCH (u:User) WHERE u.email = toLower($email) AND u.status <> 'removed'
           RETURN u.id AS id, u.status AS status, u.password_hash AS password_hash,
                  coalesce(u.password_version, 0) AS password_version""",
        email=email,
    )
    return await result.single()


async def password_hash_of(session: AsyncSession, user_id: str) -> str | None:
    result = await session.run("MATCH (u:User {id: $id}) RETURN u.password_hash AS h", id=user_id)
    record = await result.single()
    return record["h"] if record else None


async def get_for_session(session: AsyncSession, user_id: str) -> tuple[UserOut, int] | None:
    """The account and its password version (a session token must carry the same)."""
    result = await session.run(
        f"MATCH (u:User {{id: $id}}) {_RETURN}, coalesce(u.password_version, 0) AS pwv", id=user_id
    )
    record = await result.single()
    if record is None:
        return None
    data = dict(record)
    pwv = data.pop("pwv")
    return _out(data), pwv  # type: ignore[return-value]


async def set_password(session: AsyncSession, user_id: str, password_hash: str, *, must_change: bool) -> int | None:
    """New hash; the password version goes up, which ends every other sign-in. Returns the new version."""
    result = await session.run(
        """MATCH (u:User {id: $id}) WHERE u.status <> 'removed'
           SET u.password_hash = $hash, u.password_must_change = $must_change,
               u.password_version = coalesce(u.password_version, 0) + 1
           RETURN u.password_version AS v""",
        id=user_id, hash=password_hash, must_change=must_change,
    )
    record = await result.single()
    return record["v"] if record else None


async def set_role(session: AsyncSession, user_id: str, role: Role) -> UserOut | None:
    result = await session.run(
        f"MATCH (u:User {{id: $id}}) WHERE u.status <> 'removed' SET u.role = $role {_RETURN}",
        id=user_id, role=role,
    )
    return _out(await result.single())


async def set_permissions(session: AsyncSession, user_id: str, grants: PermissionsIn) -> UserOut | None:
    """Replace all permissions."""
    result = await session.run(
        f"MATCH (u:User {{id: $id}}) WHERE u.status <> 'removed' SET u.permissions = $permissions {_RETURN}",
        id=user_id, permissions=grants.permissions,
    )
    return _out(await result.single())


async def list_all(session: AsyncSession) -> list[UserOut]:
    result = await session.run(
        f"MATCH (u:User) WHERE u.status <> 'removed' {_RETURN} ORDER BY name"
    )
    return [_out(r) for r in await result.fetch(10_000)]


async def set_status(session: AsyncSession, user_id: str, status: Status) -> UserOut | None:
    result = await session.run(
        f"MATCH (u:User {{id: $id}}) WHERE u.status <> 'removed' SET u.status = $status {_RETURN}",
        id=user_id, status=status,
    )
    return _out(await result.single())


async def mark_removed(session: AsyncSession, user_id: str) -> None:
    """Keep the node (owner of past contributions) but drop personal data."""
    await session.run(
        "MATCH (u:User {id: $id}) SET u.status = 'removed', u.email = null, u.name = null, u.removed_at = datetime()",
        id=user_id,
    )


async def mark_signed_in(session: AsyncSession, user_id: str) -> UserOut | None:
    """last_sign_in is written at most hourly."""
    result = await session.run(
        f"""
        MATCH (u:User {{id: $id}})
        WITH u, u.last_sign_in IS NULL OR u.last_sign_in < datetime() - duration('PT1H') AS stale
        FOREACH (_ IN CASE WHEN stale AND u.status = 'active' THEN [1] ELSE [] END | SET u.last_sign_in = datetime())
        {_RETURN}""",
        id=user_id,
    )
    return _out(await result.single())


async def set_retention(session: AsyncSession, user_id: str, retention_days: RetentionDays) -> UserOut | None:
    """Change the keep time; it applies to all of the person's conversations at once."""
    result = await session.run(
        f"""
        MATCH (u:User {{id: $id}}) WHERE u.status <> 'removed'
        SET u.keep_days = coalesce($days, 0)
        WITH u
        OPTIONAL MATCH (s:Session {{user_id: u.id}})
        SET s.expires_at = CASE WHEN $days IS NULL THEN null
                                ELSE s.started_at + duration({{days: $days}}) END
        WITH DISTINCT u
        {_RETURN}""",
        id=user_id, days=retention_days,
    )
    return _out(await result.single())
