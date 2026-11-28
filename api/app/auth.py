"""Sign-in check for every API request (local accounts, session cookie).

A request is allowed when it carries a valid session cookie (see
services/passwords.py) whose password version matches the account's, and the
account is not disabled or removed. Role and permissions are read from the
database on every request, so a change applies immediately.
"""
from __future__ import annotations

import logging

from fastapi import Depends, HTTPException, Request, status

from app.config import get_settings
from app.graph.driver import neo4j_driver
from app.graph.repositories import user as user_repo
from app.schemas.user import UserOut
from app.services import passwords

logger = logging.getLogger(__name__)


def _unauthorized(detail: str = "Sign-in required") -> HTTPException:
    return HTTPException(status.HTTP_401_UNAUTHORIZED, detail=detail)


async def current_user(request: Request) -> UserOut:
    """The signed-in, active account making this request.

    The cookie is checked first; only a valid token opens a database session.
    """
    token = request.cookies.get(passwords.COOKIE_NAME)
    session_claims = passwords.read_session(token) if token else None
    if session_claims is None:
        raise _unauthorized()
    user_id, password_version = session_claims
    async with neo4j_driver.session(get_settings().neo4j_database) as session:
        found = await user_repo.get_for_session(session, user_id)
        if found is None or found[1] != password_version:
            raise _unauthorized("Your sign-in has ended. Please sign in again.")
        user = found[0]
        if user.status in ("disabled", "removed"):
            logger.warning("Account refused: %s is %s", user_id, user.status)
            raise HTTPException(status.HTTP_403_FORBIDDEN, "This account has no access")
        return await user_repo.mark_signed_in(session, user.id) or user


# ---------- Permissions (read fresh with the account on every request) ----------

NO_PERMISSION = "You do not have permission for this"


def require(permission: str):
    """Dependency: this permission."""

    async def check(user: UserOut = Depends(current_user)) -> UserOut:
        if not user.can(permission):
            raise HTTPException(status.HTTP_403_FORBIDDEN, NO_PERMISSION)
        return user

    check.permission = permission  # read by the test that every admin route is protected
    return check


def require_any(*permissions: str):
    """Dependency: one of these permissions (to open a list)."""

    async def check(user: UserOut = Depends(current_user)) -> UserOut:
        if not user.can_any(*permissions):
            raise HTTPException(status.HTTP_403_FORBIDDEN, NO_PERMISSION)
        return user

    check.permission = permissions
    return check
