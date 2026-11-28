"""Schemas for app accounts (local registration and sign-in)."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator

# Who the person is in the course. Admin also means every admin permission.
Role = Literal["student", "tutor", "admin"]
# Roles people can choose when they register.
SelfRole = Literal["student", "tutor"]

# What an account may do in the admin area. Practising with patients is open to every account.
Permission = Literal[
    "videos.add", "videos.remove", "knowledge.edit", "knowledge.delete", "accounts.manage", "maintenance"
]
ALL_PERMISSIONS: tuple[Permission, ...] = (
    "videos.add", "videos.remove", "knowledge.edit", "knowledge.delete", "accounts.manage", "maintenance",
)
# invited -> active (first sign-in) -> disabled; removed keeps a nameless record so
# past contributions still have an owner id.
Status = Literal["invited", "active", "disabled", "removed"]
# How long the person's patient conversations are kept: days, or None = until deleted.
RetentionDays = Literal[30, 90] | None
DEFAULT_RETENTION_DAYS = 30


class UserOut(BaseModel):
    id: str = Field(..., description="Account id")
    email: str | None
    name: str | None
    role: Role
    status: Status
    invited_by: str | None = None
    invited_at: datetime | None = None
    last_sign_in: datetime | None = None
    retention_days: RetentionDays = DEFAULT_RETENTION_DAYS
    # Signed in with a one-time password from an admin: should choose their own.
    password_must_change: bool = False
    # None = not migrated yet: derived from role (admin = everything, user = nothing).
    permissions: list[Permission] | None = Field(None, description="None = derived from the role")

    @model_validator(mode="before")
    @classmethod
    def _old_role_names(cls, data):
        # Accounts from the interview app had "user" for everyone who was not an admin.
        if isinstance(data, dict) and data.get("role") in (None, "user"):
            data = {**data, "role": "student"}
        return data

    @model_validator(mode="after")
    def _from_role(self):
        if self.role == "admin":
            self.permissions = list(ALL_PERMISSIONS)
        elif self.permissions is None:
            self.permissions = []
        return self

    def can(self, permission: str) -> bool:
        return permission in self.permissions

    def can_any(self, *permissions: str) -> bool:
        return any(p in self.permissions for p in permissions)


# Plain pattern instead of EmailStr: avoids an extra dependency.
_EMAIL = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class PermissionsIn(BaseModel):
    permissions: list[Permission] = Field(default_factory=list, max_length=len(ALL_PERMISSIONS))

    @model_validator(mode="after")
    def _sorted(self):
        self.permissions = sorted(set(self.permissions))
        return self


class AccountIn(PermissionsIn):
    """Input to POST /admin/users: the account gets a one-time password."""

    name: str = Field(..., min_length=1, max_length=100)
    email: str = Field(..., max_length=254, pattern=_EMAIL)
    role: Role = "student"


class AccountRoleIn(BaseModel):
    role: Role


class OneTimePassword(BaseModel):
    """Shown once to the admin, who hands it over; never stored in plain text."""

    user: UserOut
    password: str


class RegisterIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    email: str = Field(..., max_length=254, pattern=_EMAIL)
    password: str = Field(..., min_length=10, max_length=200)
    role: SelfRole = "student"


class LoginIn(BaseModel):
    email: str = Field(..., max_length=254)
    password: str = Field(..., max_length=200)


class PasswordChangeIn(BaseModel):
    current_password: str = Field(..., max_length=200)
    new_password: str = Field(..., min_length=10, max_length=200)


class UserSettings(BaseModel):
    """GET/PATCH /me/settings."""

    retention_days: RetentionDays = Field(
        ..., description="Keep conversations 30 or 90 days, or null = until deleted"
    )
