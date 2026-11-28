"""Sign-in check for every API request (Entra External ID access tokens).

A request is allowed when its bearer token is signed by the app's tenant, was
issued for this API, has not expired and carries the `access_as_user` scope, and
the account it belongs to is known here and not disabled. Roles come from the
app's own User node on every request, so a role change applies immediately.
"""
from __future__ import annotations

import asyncio
import logging
import time

import httpx
import jwt
from fastapi import Depends, HTTPException, Request, status

from app.config import get_settings
from app.graph.driver import neo4j_driver
from app.graph.repositories import user as user_repo
from app.schemas.user import UserOut

logger = logging.getLogger(__name__)

REQUIRED_SCOPE = "access_as_user"
# Signing keys rotate; refresh at most this often when an unknown key id shows up.
_KEYS_MIN_REFRESH_SECONDS = 300


class _TenantKeys:
    """The tenant's issuer and public signing keys, loaded once and cached."""

    def __init__(self) -> None:
        self._issuer: str | None = None
        self._jwks_uri: str | None = None
        self._keys: dict[str, jwt.PyJWK] = {}
        self._loaded_at = 0.0
        self._lock = asyncio.Lock()

    async def _load(self) -> None:
        s = get_settings()
        async with httpx.AsyncClient(timeout=10) as client:
            if self._jwks_uri is None:
                meta = (
                    await client.get(
                        f"https://{s.auth_tenant_subdomain}.ciamlogin.com/{s.auth_tenant_id}"
                        "/v2.0/.well-known/openid-configuration"
                    )
                ).raise_for_status().json()
                self._issuer, self._jwks_uri = meta["issuer"], meta["jwks_uri"]
            jwks = (await client.get(self._jwks_uri)).raise_for_status().json()
        self._keys = {k["kid"]: jwt.PyJWK(k, algorithm="RS256") for k in jwks["keys"] if k.get("kid")}
        self._loaded_at = time.monotonic()

    async def issuer(self) -> str:
        if self._issuer is None:
            async with self._lock:
                if self._issuer is None:
                    await self._load()
        return self._issuer  # type: ignore[return-value]

    async def key(self, kid: str) -> jwt.PyJWK | None:
        if kid not in self._keys and time.monotonic() - self._loaded_at > _KEYS_MIN_REFRESH_SECONDS:
            async with self._lock:
                if kid not in self._keys:
                    await self._load()
        return self._keys.get(kid)


tenant_keys = _TenantKeys()


def _unauthorized(detail: str, reason: str | None = None) -> HTTPException:
    # Why a token was refused, for the server log (never the token itself).
    logger.warning("Sign-in refused: %s", reason or detail)
    return HTTPException(
        status.HTTP_401_UNAUTHORIZED, detail=detail, headers={"WWW-Authenticate": "Bearer"}
    )


async def verify_token(token: str) -> dict:
    """The token's claims if it is valid for this API; otherwise 401."""
    try:
        kid = jwt.get_unverified_header(token).get("kid")
    except jwt.PyJWTError as exc:
        raise _unauthorized("Invalid sign-in token") from exc
    try:
        key = await tenant_keys.key(kid) if kid else None
        issuer = await tenant_keys.issuer()
    except httpx.HTTPError as exc:
        logger.exception("Could not load the sign-in keys")
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Sign-in is unavailable, try again") from exc
    if key is None:
        raise _unauthorized("Invalid sign-in token", f"unknown signing key {kid!r}")
    try:
        claims = jwt.decode(
            token,
            key=key,
            algorithms=["RS256"],
            audience=get_settings().auth_api_client_id,
            issuer=issuer,
            options={"require": ["exp", "iat", "oid"]},
            leeway=60,  # small clock differences
        )
    except jwt.ExpiredSignatureError as exc:
        raise _unauthorized("Sign-in expired") from exc
    except jwt.PyJWTError as exc:
        unverified = jwt.decode(token, options={"verify_signature": False})
        raise _unauthorized(
            "Invalid sign-in token",
            f"{type(exc).__name__}: {exc} (token aud={unverified.get('aud')!r}, iss={unverified.get('iss')!r})",
        ) from exc
    if REQUIRED_SCOPE not in claims.get("scp", "").split():
        raise _unauthorized("Token is not for this app", f"scope {claims.get('scp')!r} lacks {REQUIRED_SCOPE}")
    return claims


async def current_user(request: Request) -> UserOut:
    """The signed-in, active account making this request.

    The token is checked first; only a valid sign-in opens a database session.
    """
    header = request.headers.get("Authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise _unauthorized("Sign-in required")
    claims = await verify_token(token)
    async with neo4j_driver.session(get_settings().neo4j_database) as session:
        user = await user_repo.get(session, claims["oid"])
        if user is None or user.status in ("disabled", "removed"):
            logger.warning("Account refused: %s is %s", claims["oid"], user.status if user else "unknown")
            raise HTTPException(status.HTTP_403_FORBIDDEN, "This account has no access")
        # Activates an invited account on its first request and records the sign-in
        # (the repository writes it at most once per hour).
        return await user_repo.mark_signed_in(session, user.id) or user


# ---------- Permissions (read fresh with the account on every request) ----------

NO_PERMISSION = "You do not have permission for this"


def require(permission: str):
    """Dependency: the permission for all companies (global actions such as accounts)."""

    async def check(user: UserOut = Depends(current_user)) -> UserOut:
        if not user.can(permission):
            raise HTTPException(status.HTTP_403_FORBIDDEN, NO_PERMISSION)
        return user

    check.permission = permission  # read by the test that every admin route is protected
    return check


def require_any(*permissions: str):
    """Dependency: one of these permissions, for at least one company (to open a list)."""

    async def check(user: UserOut = Depends(current_user)) -> UserOut:
        if not user.can_any(*permissions):
            raise HTTPException(status.HTTP_403_FORBIDDEN, NO_PERMISSION)
        return user

    check.permission = permissions
    return check


def ensure(user: UserOut, permission: str, company: str | None) -> None:
    """For an item of `company` (None = not tied to a company, e.g. a general video):
    the permission for all companies, or for this company."""
    if not user.can(permission, company):
        raise HTTPException(status.HTTP_403_FORBIDDEN, NO_PERMISSION)
