"""Accounts in the Entra External ID tenant, through Microsoft Graph.

The API acts as its own app registration with the application permission
User.ReadWrite.All in that tenant only. It signs in with a Key Vault
certificate whose key never leaves the vault (see graph_signin.py).

Passwords: Graph requires one when creating an email account. A random
placeholder is generated and discarded right away (never stored, logged or
sent); the person sets their own password with "Forgot password" and an email
code. See docs/auth-setup.md.
"""
from __future__ import annotations

import logging
import secrets
import string
from dataclasses import dataclass

import httpx
from azure.core.exceptions import AzureError

from app.config import get_settings
from app.services import graph_signin

logger = logging.getLogger(__name__)

GRAPH = "https://graph.microsoft.com/v1.0"
SCOPE = "https://graph.microsoft.com/.default"


class GraphError(RuntimeError):
    """Graph refused or failed; the message is safe to log, not meant for end users."""


class GraphNotConfigured(GraphError):
    """Sign-in to Graph cannot work until the setup is fixed (certificate, Key Vault access, upload)."""


class AccountExists(GraphError):
    """An account with this email already exists in the tenant."""


@dataclass
class TenantAccount:
    id: str
    email: str
    name: str
    enabled: bool


async def close() -> None:
    """Called on shutdown."""
    graph_signin.close()


async def _request(method: str, path: str, **kwargs) -> httpx.Response:
    try:
        token = (await graph_signin.get_signin().get_token(SCOPE)).token
    except graph_signin.SignInNotConfigured as exc:
        raise GraphNotConfigured(str(exc)) from exc
    except AzureError as exc:  # e.g. Entra or Key Vault not reachable: worth a retry
        raise GraphError(f"Graph sign-in failed: {type(exc).__name__}") from exc
    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.request(
            method, f"{GRAPH}{path}", headers={"Authorization": f"Bearer {token}"}, **kwargs
        )
    if response.is_error:
        error = response.json().get("error", {}) if response.content else {}
        message = f"Graph {method} {path.split('?')[0]}: {response.status_code} {error.get('message', '')}"
        if response.status_code == 400 and "already exists" in error.get("message", "").lower():
            raise AccountExists(message)
        raise GraphError(message)
    return response


def _placeholder_password() -> str:
    """Satisfies Graph's password rule; discarded immediately, nobody ever knows it."""
    alphabet = string.ascii_letters + string.digits + "!@#$%^&*-_=+"
    return "".join(secrets.choice(alphabet) for _ in range(32)) + "aA1!"


def _issuer() -> str:
    return f"{get_settings().auth_tenant_subdomain}.onmicrosoft.com"


def _account(user: dict) -> TenantAccount:
    email = next(
        (i["issuerAssignedId"] for i in user.get("identities", []) if i.get("signInType") == "emailAddress"),
        user.get("mail") or "",
    )
    return TenantAccount(id=user["id"], email=email, name=user.get("displayName") or "", enabled=user.get("accountEnabled", True))  # not returned on create


async def create_account(email: str, name: str) -> TenantAccount:
    """An email sign-in account nobody can use until its owner sets a password."""
    response = await _request(
        "POST",
        "/users",
        json={
            "displayName": name,
            "mail": email,
            "identities": [{"signInType": "emailAddress", "issuer": _issuer(), "issuerAssignedId": email}],
            "passwordProfile": {"password": _placeholder_password(), "forceChangePasswordNextSignIn": False},
            "passwordPolicies": "DisablePasswordExpiration",
        },
    )
    return _account(response.json())


async def find_by_email(email: str) -> TenantAccount | None:
    escaped = email.replace("'", "''")
    response = await _request(
        "GET",
        "/users?$select=id,displayName,mail,identities,accountEnabled"
        f"&$filter=identities/any(i:i/issuer eq '{_issuer()}' and i/issuerAssignedId eq '{escaped}')",
    )
    users = response.json().get("value", [])
    return _account(users[0]) if users else None


async def set_enabled(account_id: str, enabled: bool) -> None:
    await _request("PATCH", f"/users/{account_id}", json={"accountEnabled": enabled})
    if not enabled:
        # End existing sign-ins; already issued access tokens are refused by our
        # API anyway, because it checks the account's status on every request.
        await _request("POST", f"/users/{account_id}/revokeSignInSessions")


async def delete_account(account_id: str) -> None:
    await _request("DELETE", f"/users/{account_id}")
