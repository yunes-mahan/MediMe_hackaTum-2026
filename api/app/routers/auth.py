"""Registration, sign-in and sign-out (local accounts, session cookie).

Open endpoints: no sign-in needed to reach them. Passwords never appear in a
response or a log line.
"""
from __future__ import annotations

import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, Response, status
from neo4j import AsyncSession

from app.config import get_settings
from app.graph.driver import get_neo4j_session
from app.graph.repositories import activity
from app.graph.repositories import user as repo
from app.schemas.user import LoginIn, RegisterIn, UserOut
from app.services import passwords

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["auth"])

WRONG = "Email or password is wrong"


def set_session_cookie(response: Response, user_id: str, password_version: int) -> None:
    response.set_cookie(
        passwords.COOKIE_NAME,
        passwords.session_token(user_id, password_version),
        max_age=passwords.SESSION_SECONDS,
        httponly=True,
        samesite="lax",
        secure=get_settings().cookie_secure,
        path="/",
    )


@router.post("/register", status_code=201, response_model=UserOut)
async def register(body: RegisterIn, response: Response, session: AsyncSession = Depends(get_neo4j_session)) -> UserOut:
    """Create an account and sign in. The first account of a new database becomes admin."""
    settings = get_settings()
    existing = await repo.list_all(session)
    if existing and not settings.registration_open:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Registration is closed. Ask an admin for an account.")
    user = await repo.create(
        session,
        user_id=str(uuid.uuid4()),
        email=body.email.strip().lower(),
        name=body.name.strip(),
        role=body.role,
        password_hash=passwords.hash_password(body.password),
        password_must_change=False,
        first_becomes_admin=True,
    )
    if user is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists")
    await activity.record(session, actor_id=user.id, action="account.register", item_kind="account",
                          item_id=user.id, item_label=user.name)
    set_session_cookie(response, user.id, 1)
    return user


@router.post("/login", response_model=UserOut)
async def login(body: LoginIn, response: Response, session: AsyncSession = Depends(get_neo4j_session)) -> UserOut:
    email = body.email.strip().lower()
    if passwords.login_throttle.blocked(email):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many attempts. Try again in 15 minutes.")
    found = await repo.credentials(session, email)
    if not passwords.verify_password(body.password, found["password_hash"] if found else None):
        passwords.login_throttle.failed(email)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, WRONG)
    if found["status"] == "disabled":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "This account has no access")
    passwords.login_throttle.succeeded(email)
    set_session_cookie(response, found["id"], found["password_version"])
    user = await repo.mark_signed_in(session, found["id"])
    return user  # type: ignore[return-value]


@router.post("/logout", status_code=204)
async def logout(response: Response) -> None:
    response.delete_cookie(passwords.COOKIE_NAME, path="/", samesite="lax", secure=get_settings().cookie_secure)
