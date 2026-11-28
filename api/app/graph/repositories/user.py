"""App accounts: permissions and status per person. Credentials live in Entra, never here."""
from __future__ import annotations

from neo4j import AsyncSession

from app.schemas.user import DEFAULT_RETENTION_DAYS, PermissionsIn, RetentionDays, Role, Status, UserOut

# keep_days: 30 or 90, 0 = until deleted; missing = the default (30). Stored this
# way so "not set yet" can never be mistaken for "keep forever".
_FIELDS = """
u.id AS id, u.email AS email, u.name AS name, u.role AS role, u.status AS status,
u.invited_by AS invited_by, u.invited_at AS invited_at, u.last_sign_in AS last_sign_in,
u.keep_days AS keep_days, u.permissions AS permissions
"""
# Every query ends with this: the account plus its per-company grants.
_RETURN = """
WITH u
OPTIONAL MATCH (u)-[may:MAY]->(gc:Company)
WITH u, [g IN collect({company: gc.name, permissions: may.permissions}) WHERE g.company IS NOT NULL] AS grants
RETURN """ + _FIELDS + ", grants"



def _out(record) -> UserOut | None:
    if record is None:
        return None
    data = dict(record)
    keep_days = data.pop("keep_days")
    data["company_permissions"] = {g["company"]: g["permissions"] for g in data.pop("grants", []) or []}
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
    grants: PermissionsIn,
    invited_by: str | None,
) -> UserOut:
    # role is still written for older app versions: admin = may manage accounts.
    role: Role = "admin" if "accounts.manage" in grants.permissions else "user"
    await session.run(
        """
        CREATE (u:User {
            id: $id, email: toLower($email), name: $name, role: $role, status: 'invited',
            invited_by: $invited_by, invited_at: datetime()
        })""",
        id=user_id, email=email, name=name, role=role, invited_by=invited_by,
    )
    return await set_permissions(session, user_id, grants)


async def unknown_companies(session: AsyncSession, names: list[str]) -> list[str]:
    record = await (
        await session.run(
            """UNWIND $names AS name OPTIONAL MATCH (c:Company {name: name})
               WITH name, c WHERE c IS NULL RETURN collect(name) AS missing""",
            names=names,
        )
    ).single()
    return record["missing"] if record else []


async def set_permissions(session: AsyncSession, user_id: str, grants: PermissionsIn) -> UserOut | None:
    """Replace all permissions. Company grants for companies that do not exist are refused."""
    if missing := await unknown_companies(session, list(grants.company_permissions)):
        raise ValueError(f"Unknown company: {', '.join(missing)}")
    result = await session.run(
        f"""
        MATCH (u:User {{id: $id}}) WHERE u.status <> 'removed'
        SET u.permissions = $permissions,
            u.role = CASE WHEN 'accounts.manage' IN $permissions THEN 'admin' ELSE 'user' END
        WITH u
        OPTIONAL MATCH (u)-[old:MAY]->(:Company)
        DELETE old
        WITH DISTINCT u
        UNWIND (CASE WHEN size($grants) = 0 THEN [null] ELSE $grants END) AS grant
        OPTIONAL MATCH (c:Company {{name: grant.company}})
        FOREACH (_ IN CASE WHEN c IS NULL THEN [] ELSE [1] END |
            CREATE (u)-[:MAY {{permissions: grant.permissions}}]->(c))
        WITH DISTINCT u
        {_RETURN}""",
        id=user_id,
        permissions=grants.permissions,
        grants=[{"company": c, "permissions": p} for c, p in grants.company_permissions.items()],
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
    """First sign-in activates an invited account; last_sign_in is written at most hourly."""
    result = await session.run(
        f"""
        MATCH (u:User {{id: $id}})
        WITH u, u.status = 'invited' AS first,
             u.last_sign_in IS NULL OR u.last_sign_in < datetime() - duration('PT1H') AS stale
        FOREACH (_ IN CASE WHEN first THEN [1] ELSE [] END | SET u.status = 'active')
        FOREACH (_ IN CASE WHEN stale AND u.status = 'active' THEN [1] ELSE [] END | SET u.last_sign_in = datetime())
        {_RETURN}""",
        id=user_id,
    )
    return _out(await result.single())


async def set_retention(session: AsyncSession, user_id: str, retention_days: RetentionDays) -> UserOut | None:
    """Change the keep time; it applies to all of the person's interviews at once."""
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
