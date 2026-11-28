## Decisions

- **Password hashing with `hashlib.scrypt`** (n=2^14, r=8, p=1, 16-byte salt):
  in the standard library, memory-hard, no new dependency. Stored as
  `scrypt$n$r$p$salt$hash`; the hash never leaves the repository layer.
- **Session = signed JWT (HS256, `AUTH_SECRET`) in an httpOnly cookie**
  `pp_session`, SameSite=Lax, 14 days, `Secure` from `COOKIE_SECURE`.
  localhost:3000 and :8001 are the same site, so the browser sends the cookie
  with `credentials: "include"`; scripts on the page cannot read it. Each
  request re-reads the account, so disabling works at once. The token carries a
  password version: changing or resetting a password ends other sign-ins.
- **Login throttle**: after 5 failed attempts for an email within 15 minutes,
  further attempts answer 429 until the window passes (in memory; one API
  process).
- **Roles**: `User.role` is `student | tutor | admin`. Old values `user` read as
  `student`. `admin` implies every permission (`UserOut.can`). At least one
  active admin must remain (role change, disable, remove).
- **First account becomes admin** so a fresh install needs no script; later
  accounts choose student or tutor. `REGISTRATION_OPEN=false` closes
  self-registration (admins still add people).
- **One-time passwords from admins** are 12 random characters, shown once in
  the admin page, never stored in plain text or logged.
