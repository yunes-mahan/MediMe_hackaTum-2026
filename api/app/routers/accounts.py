"""Who am I, and account management for admins (accounts live in Entra External ID)."""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from neo4j import AsyncSession

from app.auth import current_user, require
from app.graph.driver import get_neo4j_session
from app.graph.repositories import history as history_repo
from app.graph.repositories import peer_feedback as peer_repo
from app.graph.repositories import activity
from app.graph.repositories import user as repo
from app.schemas.user import AccountCreated, AccountIn, PermissionsIn, UserOut, UserSettings
from app.services import accounts_graph, invitations, recordings

logger = logging.getLogger(__name__)

me_router = APIRouter(tags=["accounts"])
# Every account endpoint needs Manage accounts (on top of the sign-in check).
admin_router = APIRouter(
    prefix="/admin/users", tags=["accounts"], dependencies=[Depends(require("accounts.manage"))]
)


def _grants(user: UserOut) -> dict:
    """Permissions as stored in the activity log (before/after)."""
    return {"permissions": user.permissions, "company_permissions": user.company_permissions}


async def _managers_left(session: AsyncSession, without: str) -> int:
    """Active or invited accounts other than `without` that may manage accounts."""
    return sum(
        1 for u in await repo.list_all(session)
        if u.id != without and u.status in ("active", "invited") and u.can("accounts.manage")
    )

SPAM_HINT = "Ask the person to check their spam folder."


@me_router.get("/me", response_model=UserOut)
async def me(user: UserOut = Depends(current_user)) -> UserOut:
    return user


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


@admin_router.post("", status_code=201, response_model=AccountCreated)
async def add_account(
    body: AccountIn,
    session: AsyncSession = Depends(get_neo4j_session),
    admin: UserOut = Depends(current_user),
) -> AccountCreated:
    email = body.email.strip().lower()
    if await repo.get_by_email(session, email):
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists")
    # Checked before anything is created in the sign-in tenant.
    if missing := await repo.unknown_companies(session, list(body.company_permissions)):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Unknown company: {', '.join(missing)}")
    try:
        account = await accounts_graph.create_account(email, body.name.strip())
    except accounts_graph.AccountExists as exc:
        # A sign-in account without an app account (e.g. created by hand): link it.
        account = await accounts_graph.find_by_email(email)
        if account is None:  # just created elsewhere and not searchable yet
            raise HTTPException(
                status.HTTP_409_CONFLICT, "This email already has a sign-in account. Try again in a minute."
            ) from exc
    except accounts_graph.GraphNotConfigured:
        raise  # 503 with a clear message, see main.py
    except accounts_graph.GraphError as exc:
        logger.exception("Creating the sign-in account failed")
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Could not create the account. Please try again.") from exc
    try:
        user = await repo.create(
            session, user_id=account.id, email=email, name=body.name.strip(),
            grants=PermissionsIn(permissions=body.permissions, company_permissions=body.company_permissions),
            invited_by=admin.id,
        )
        await activity.record(
            session, actor_id=admin.id, action="account.invite", item_kind="account", item_id=user.id,
            item_label=user.name, changes={"after": _grants(user)},
        )
    except Exception:
        # Do not leave a sign-in account behind that the app does not know.
        await accounts_graph.delete_account(account.id)
        raise
    try:
        await invitations.send_invitation(email, user.name or "", invited_by=admin.name)
    except Exception:
        logger.exception("Invitation email to %s failed", email)
        return AccountCreated(
            user=user, email_sent=False, message="Account created, but the invitation email failed. Use Resend."
        )
    return AccountCreated(user=user, email_sent=True, message=f"Invitation sent. {SPAM_HINT}")


async def _target(session: AsyncSession, user_id: str) -> UserOut:
    user = await repo.get(session, user_id)
    if user is None or user.status == "removed":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Account not found")
    return user


def _not_self(admin: UserOut, user_id: str, action: str) -> None:
    if admin.id == user_id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"You cannot {action} your own account")


@admin_router.post("/{user_id}/resend", response_model=AccountCreated)
async def resend_invitation(
    user_id: str,
    session: AsyncSession = Depends(get_neo4j_session),
    admin: UserOut = Depends(current_user),
) -> AccountCreated:
    user = await _target(session, user_id)
    if user.status != "invited":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Only invited accounts get an invitation")
    try:
        await invitations.send_invitation(user.email or "", user.name or "", invited_by=admin.name)
    except Exception as exc:
        logger.exception("Resending the invitation to %s failed", user.email)
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "The invitation email failed. Please try again.") from exc
    return AccountCreated(user=user, email_sent=True, message=f"Invitation sent again. {SPAM_HINT}")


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
    try:
        user = await repo.set_permissions(session, user_id, body)
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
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
    if target.can("accounts.manage") and not await _managers_left(session, without=user_id):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "At least one account must keep Manage accounts")
    # App first: the API refuses the account immediately, even if Graph is slow.
    user = await repo.set_status(session, user_id, "disabled")
    await accounts_graph.set_enabled(user_id, False)
    await activity.record(session, actor_id=admin.id, action="account.disable", item_kind="account",
                          item_id=user_id, item_label=user.name)
    return user


@admin_router.post("/{user_id}/enable", response_model=UserOut)
async def enable_account(
    user_id: str, session: AsyncSession = Depends(get_neo4j_session), admin: UserOut = Depends(current_user)
) -> UserOut:
    user = await _target(session, user_id)
    await accounts_graph.set_enabled(user_id, True)
    # Back to where it was: never signed in = still invited.
    updated = await repo.set_status(session, user_id, "active" if user.last_sign_in else "invited")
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
    if target.can("accounts.manage") and not await _managers_left(session, without=user_id):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "At least one account must keep Manage accounts")
    # Their interviews and recordings are personal: deleted with the account.
    for blob in await history_repo.delete_all_for_user(session, user_id):
        try:
            await recordings.delete_recording(blob)
        except Exception:
            logger.exception("Could not delete recording %s; left for the cleanup", blob)
    # As a colleague: open requests go; feedback already given stays, without a name.
    await peer_repo.remove_reviewer(session, user_id)
    await repo.mark_removed(session, user_id)  # keeps a nameless owner record for contributions
    await accounts_graph.delete_account(user_id)
    # The label is the name at removal time; the entry keeps no other personal data.
    await activity.record(session, actor_id=admin.id, action="account.remove", item_kind="account",
                          item_id=user_id, item_label=target.name)
