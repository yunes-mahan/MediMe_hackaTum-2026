"""Who am I, own password, and account management for admins."""
from __future__ import annotations

import logging

import uuid

from fastapi import APIRouter, Depends, HTTPException, Response, status
from neo4j import AsyncSession

from app.auth import current_user, require
from app.graph.driver import get_neo4j_session
from app.graph.repositories import notifications as notifications_repo
from app.graph.repositories import patient_session as patient_session_repo
from app.graph.repositories import practice_attempt as practice_attempt_repo
from app.graph.repositories import activity
from app.graph.repositories import user as repo
from app.routers.auth import set_session_cookie
from app.schemas.user import (
    AccountIn,
    AccountRoleIn,
    OneTimePassword,
    PasswordChangeIn,
    PermissionsIn,
    UserOut,
    UserSettings,
)
from app.services import passwords, recordings

logger = logging.getLogger(__name__)

me_router = APIRouter(tags=["accounts"])
# Every account endpoint needs Manage accounts (on top of the sign-in check).
admin_router = APIRouter(
    prefix="/admin/users", tags=["accounts"], dependencies=[Depends(require("accounts.manage"))]
)


def _grants(user: UserOut) -> dict:
    """Permissions as stored in the activity log (before/after)."""
    return {"permissions": user.permissions}


async def _managers_left(session: AsyncSession, without: str) -> int:
    """Active accounts other than `without` that may manage accounts."""
    return sum(
        1 for u in await repo.list_all(session)
        if u.id != without and u.status == "active" and u.can("accounts.manage")
    )


async def _admins_left(session: AsyncSession, without: str) -> int:
    """Active admins other than `without`."""
    return sum(1 for u in await repo.list_all(session) if u.id != without and u.status == "active" and u.role == "admin")


async def _guard_last_admin(session: AsyncSession, target: UserOut) -> None:
    if target.role == "admin" and not await _admins_left(session, without=target.id):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "At least one active admin must remain")
    if target.can("accounts.manage") and not await _managers_left(session, without=target.id):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "At least one account must keep Manage accounts")


@me_router.get("/me", response_model=UserOut)
async def me(user: UserOut = Depends(current_user)) -> UserOut:
    return user


@me_router.post("/me/password", status_code=204)
async def change_my_password(
    body: PasswordChangeIn,
    response: Response,
    session: AsyncSession = Depends(get_neo4j_session),
    user: UserOut = Depends(current_user),
) -> None:
    """New own password; other sign-ins end, this one continues."""
    if not passwords.verify_password(body.current_password, await repo.password_hash_of(session, user.id)):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "The current password is wrong")
    version = await repo.set_password(session, user.id, passwords.hash_password(body.new_password), must_change=False)
    if version is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Account not found")
    set_session_cookie(response, user.id, version)


@me_router.get("/me/settings", response_model=UserSettings)
async def my_settings(user: UserOut = Depends(current_user)) -> UserSettings:
    return UserSettings(retention_days=user.retention_days)


@me_router.patch("/me/settings", response_model=UserSettings)
async def change_my_settings(
    body: UserSettings,
    session: AsyncSession = Depends(get_neo4j_session),
    user: UserOut = Depends(current_user),
) -> UserSettings:
    updated = await repo.set_retention(session, user.id, body.retention_days)
    return UserSettings(retention_days=updated.retention_days if updated else body.retention_days)


@admin_router.get("", response_model=list[UserOut])
async def list_accounts(session: AsyncSession = Depends(get_neo4j_session)) -> list[UserOut]:
    return await repo.list_all(session)


@admin_router.post("", status_code=201, response_model=OneTimePassword)
async def add_account(
    body: AccountIn,
    session: AsyncSession = Depends(get_neo4j_session),
    admin: UserOut = Depends(current_user),
) -> OneTimePassword:
    """A new account with a one-time password the admin hands over (shown once)."""
    password = passwords.one_time_password()
    user = await repo.create(
        session,
        user_id=str(uuid.uuid4()),
        email=body.email.strip().lower(),
        name=body.name.strip(),
        role=body.role,
        password_hash=passwords.hash_password(password),
        password_must_change=True,
        grants=PermissionsIn(permissions=body.permissions),
        invited_by=admin.id,
    )
    if user is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists")
    await activity.record(
        session, actor_id=admin.id, action="account.invite", item_kind="account", item_id=user.id,
        item_label=user.name, changes={"after": {**_grants(user), "role": user.role}},
    )
    return OneTimePassword(user=user, password=password)


async def _target(session: AsyncSession, user_id: str) -> UserOut:
    user = await repo.get(session, user_id)
    if user is None or user.status == "removed":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Account not found")
    return user


def _not_self(admin: UserOut, user_id: str, action: str) -> None:
    if admin.id == user_id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"You cannot {action} your own account")


@admin_router.post("/{user_id}/password", response_model=OneTimePassword)
async def new_one_time_password(
    user_id: str,
    session: AsyncSession = Depends(get_neo4j_session),
    admin: UserOut = Depends(current_user),
) -> OneTimePassword:
    """For someone who forgot their password: a new one-time password; their sign-ins end."""
    _not_self(admin, user_id, "reset the password of")
    user = await _target(session, user_id)
    password = passwords.one_time_password()
    await repo.set_password(session, user_id, passwords.hash_password(password), must_change=True)
    await activity.record(session, actor_id=admin.id, action="account.password", item_kind="account",
                          item_id=user_id, item_label=user.name)
    return OneTimePassword(user=await _target(session, user_id), password=password)


@admin_router.put("/{user_id}/role", response_model=UserOut)
async def change_role(
    user_id: str,
    body: AccountRoleIn,
    session: AsyncSession = Depends(get_neo4j_session),
    admin: UserOut = Depends(current_user),
) -> UserOut:
    before = await _target(session, user_id)
    if before.role == "admin" and body.role != "admin":
        await _guard_last_admin(session, before)
    user = await repo.set_role(session, user_id, body.role)
    await activity.record(
        session, actor_id=admin.id, action="account.role", item_kind="account", item_id=user_id,
        item_label=user.name, changes={"before": {"role": before.role}, "after": {"role": body.role}},
    )
    return user  # type: ignore[return-value]


@admin_router.put("/{user_id}/permissions", response_model=UserOut)
async def change_permissions(
    user_id: str,
    body: PermissionsIn,
    session: AsyncSession = Depends(get_neo4j_session),
    admin: UserOut = Depends(current_user),
) -> UserOut:
    before = await _target(session, user_id)
    if "accounts.manage" not in body.permissions and before.can("accounts.manage"):
        if admin.id == user_id:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "You cannot take Manage accounts from yourself")
        if not await _managers_left(session, without=user_id):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "At least one account must keep Manage accounts")
    user = await repo.set_permissions(session, user_id, body)
    await activity.record(
        session, actor_id=admin.id, action="account.permissions", item_kind="account", item_id=user_id,
        item_label=user.name, changes={"before": _grants(before), "after": _grants(user)},
    )
    return user


@admin_router.post("/{user_id}/disable", response_model=UserOut)
async def disable_account(
    user_id: str,
    session: AsyncSession = Depends(get_neo4j_session),
    admin: UserOut = Depends(current_user),
) -> UserOut:
    _not_self(admin, user_id, "disable")
    target = await _target(session, user_id)
    await _guard_last_admin(session, target)
    user = await repo.set_status(session, user_id, "disabled")
    await activity.record(session, actor_id=admin.id, action="account.disable", item_kind="account",
                          item_id=user_id, item_label=user.name)
    return user


@admin_router.post("/{user_id}/enable", response_model=UserOut)
async def enable_account(
    user_id: str, session: AsyncSession = Depends(get_neo4j_session), admin: UserOut = Depends(current_user)
) -> UserOut:
    user = await _target(session, user_id)
    updated = await repo.set_status(session, user_id, "active")
    await activity.record(session, actor_id=admin.id, action="account.enable", item_kind="account",
                          item_id=user_id, item_label=user.name)
    return updated


@admin_router.delete("/{user_id}", status_code=204)
async def remove_account(
    user_id: str,
    session: AsyncSession = Depends(get_neo4j_session),
    admin: UserOut = Depends(current_user),
) -> None:
    _not_self(admin, user_id, "remove")
    target = await _target(session, user_id)
    await _guard_last_admin(session, target)
    # Their conversations are personal: deleted with the account, with recordings, shares and done marks.
    for name in await patient_session_repo.delete_all_for_user(session, user_id):
        try:
            await recordings.delete(name)
        except Exception:
            logger.exception("Could not delete recording %s; left for the cleanup", name)
    await practice_attempt_repo.delete_all_for_user(session, user_id)
    # As a tutor: open requests go; reviews already given stay, without a name.
    await notifications_repo.remove_reviewer(session, user_id)
    await repo.mark_removed(session, user_id)  # keeps a nameless record for the activity log
    # The label is the name at removal time; the entry keeps no other personal data.
    await activity.record(session, actor_id=admin.id, action="account.remove", item_kind="account",
                          item_id=user_id, item_label=target.name)
