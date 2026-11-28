## Why

Students, tutors and admins need their own accounts: progress, done cases and
shared sessions belong to a person. The copy still has Microsoft Entra
sign-in (switched off) and a temporary development user that makes everyone
the same admin. A course cannot use that.

## What Changes

- Registration and login with email and password, stored in Neo4j (scrypt
  hash). Sign-in lasts 14 days in an httpOnly cookie.
- Roles: student, tutor, admin. People register as student or tutor. The very
  first account becomes admin. Admins can change roles.
- Admins add accounts with a one-time password they hand over, and can set a
  new one-time password for someone who forgot theirs. Everyone can change
  their own password.
- Admin role = every admin permission; the per-permission editor stays for
  giving tutors single permissions.
- **BREAKING**: removes the development user (`DEV_USER`), the Entra token
  check, the Graph and invitation stubs and the welcome page.
- `scripts.create_admin` creates an admin from the command line.

## Out of scope

- Password reset by email (no mail service locally); admins set a one-time
  password instead.
- Tutor features (sharing sessions): `share-with-tutor`.

## Impact

API: `auth.py`, new `services/passwords.py`, `routers/auth.py`, accounts
router, user schema and repository, config. Web: login and register pages,
auth gate, user menu, admin accounts page, account settings.
