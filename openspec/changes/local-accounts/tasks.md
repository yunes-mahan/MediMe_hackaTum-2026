## 1. Backend

- [x] 1.1 Settings: AUTH_SECRET, COOKIE_SECURE, REGISTRATION_OPEN; remove DEV_USER and Entra settings
- [x] 1.2 `services/passwords.py` (scrypt) and session tokens
- [x] 1.3 User repository: password hash, password version, roles, first account admin
- [x] 1.4 `routers/auth.py`: register, login (throttled), logout; `/me/password`
- [x] 1.5 `current_user` from the cookie; Entra code, Graph and invitation stubs removed
- [x] 1.6 Admin: add with one-time password, new one-time password, role change, last-admin guard
- [x] 1.7 `scripts.create_admin`; tests pass

## 2. Frontend

- [x] 2.1 Login and register pages; auth gate redirects to login; sign out
- [x] 2.2 Admin accounts page: roles, add with one-time password, new password
- [x] 2.3 Change own password; welcome page removed
- [x] 2.4 Build and lint pass

## 3. Verify

- [x] 3.1 In the containers: register first admin, add a student, sign in as student, admin pages refused
- [x] 3.2 `openspec validate local-accounts`
- [ ] 3.3 User tests; then commit
