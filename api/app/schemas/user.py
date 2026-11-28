"""Schemas for app accounts (sign-in itself lives in Entra External ID)."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator

# Kept while old data and images still use it; access is decided by permissions.
Role = Literal["admin", "user"]

# What an account may do in the admin area. Practising, interviews and
# contributing are open to every account.
Permission = Literal[
    "videos.add", "videos.remove", "knowledge.edit", "knowledge.delete", "accounts.manage", "maintenance"
]
ALL_PERMISSIONS: tuple[Permission, ...] = (
    "videos.add", "videos.remove", "knowledge.edit", "knowledge.delete", "accounts.manage", "maintenance",
)
# These can also be granted for single companies; the others are global only.
SCOPED_PERMISSIONS: frozenset[str] = frozenset({"videos.add", "videos.remove", "knowledge.edit", "knowledge.delete"})
# invited -> active (first sign-in) -> disabled; removed keeps a nameless record so
# past contributions still have an owner id.
Status = Literal["invited", "active", "disabled", "removed"]
# How long the person's interviews are kept: days, or None = until they delete them.
RetentionDays = Literal[30, 90] | None
DEFAULT_RETENTION_DAYS = 30


class UserOut(BaseModel):
    id: str = Field(..., description="Entra object id (the token's oid claim)")
    email: str | None
    name: str | None
    role: Role
    status: Status
    invited_by: str | None = None
    invited_at: datetime | None = None
    last_sign_in: datetime | None = None
    retention_days: RetentionDays = DEFAULT_RETENTION_DAYS
    # None = not migrated yet: derived from role (admin = everything, user = nothing).
    permissions: list[Permission] | None = Field(None, description="Granted for all companies")
    company_permissions: dict[str, list[Permission]] = Field(
        default_factory=dict, description="Company name -> permissions granted for that company only"
    )

    @model_validator(mode="after")
    def _from_role(self):
        if self.permissions is None:
            self.permissions = list(ALL_PERMISSIONS) if self.role == "admin" else []
        return self

    def can(self, permission: str, company: str | None = None) -> bool:
        """Granted for all companies, or for this company."""
        if permission in self.permissions:
            return True
        return company is not None and permission in self.company_permissions.get(company, [])

    def companies(self, *permissions: str) -> list[str] | None:
        """Where any of these permissions applies: None = all companies, else those named (maybe none)."""
        if any(p in self.permissions for p in permissions):
            return None
        return sorted(c for c, granted in self.company_permissions.items() if any(p in granted for p in permissions))

    def can_any(self, *permissions: str) -> bool:
        """Has one of these permissions anywhere (for opening a list)."""
        scope = self.companies(*permissions)
        return scope is None or bool(scope)


# Plain pattern instead of EmailStr: avoids an extra dependency; Entra validates too.
_EMAIL = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class PermissionsIn(BaseModel):
    """Global permissions and, for the scoped ones, single companies."""

    permissions: list[Permission] = Field(default_factory=list, max_length=len(ALL_PERMISSIONS))
    company_permissions: dict[str, list[Permission]] = Field(default_factory=dict, max_length=200)

    @model_validator(mode="after")
    def _only_scoped_per_company(self):
        self.permissions = sorted(set(self.permissions))
        cleaned: dict[str, list[Permission]] = {}
        for company, granted in self.company_permissions.items():
            if not company.strip() or len(company) > 100:
                raise ValueError("company names must be 1-100 characters")
            if not set(granted) <= SCOPED_PERMISSIONS:
                raise ValueError("only video and knowledge permissions can be given per company")
            # Granted for all companies already: a company grant would add nothing.
            extra = sorted(set(granted) - set(self.permissions))
            if extra:
                cleaned[company.strip()] = extra
        self.company_permissions = cleaned
        return self


class AccountIn(PermissionsIn):
    """Input to POST /admin/users."""

    name: str = Field(..., min_length=1, max_length=100)
    email: str = Field(..., max_length=254, pattern=_EMAIL)


class AccountRoleIn(BaseModel):
    role: Role


class AccountCreated(BaseModel):
    user: UserOut
    email_sent: bool
    message: str


class UserSettings(BaseModel):
    """GET/PATCH /me/settings."""

    retention_days: RetentionDays = Field(
        ..., description="Keep interviews 30 or 90 days, or null = until deleted"
    )
