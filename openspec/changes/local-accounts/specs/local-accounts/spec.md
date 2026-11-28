## ADDED Requirements

### Requirement: Registration and login with email and password
People SHALL register with name, email, password (at least 10 characters) and
the role student or tutor, and sign in with email and password. Passwords MUST
be stored only as a salted, memory-hard hash and MUST NOT appear in responses
or logs. The very first account SHALL become admin.

#### Scenario: First account
- **WHEN** someone registers on a database without accounts
- **THEN** the account is created as admin and signed in

#### Scenario: Wrong password
- **WHEN** someone signs in with a wrong password
- **THEN** the API answers 401 with "Email or password is wrong" and sets no cookie

#### Scenario: Too many attempts
- **WHEN** 5 sign-ins for the same email failed within 15 minutes
- **THEN** further attempts answer 429 until the window has passed

### Requirement: Sign-in by httpOnly cookie
A successful sign-in SHALL set an httpOnly session cookie valid for 14 days.
Every API endpoint except health, auth and signed file links SHALL require it
and SHALL answer 401 without it. Disabled or removed accounts MUST be refused
with 403 at once.

#### Scenario: No cookie
- **WHEN** a request to `/me` has no session cookie
- **THEN** the API answers 401

#### Scenario: Password changed elsewhere
- **WHEN** a person changes their password
- **THEN** sign-ins made with the old password stop working

### Requirement: Roles student, tutor and admin
Each account SHALL have one role. Admins SHALL have every admin permission and
MAY change roles, add accounts with a one-time password, and set a new
one-time password. At least one active admin MUST remain.

#### Scenario: Last admin
- **WHEN** the only admin tries to make themselves a student
- **THEN** the API refuses with 400

#### Scenario: Admin adds a tutor
- **WHEN** an admin adds a tutor
- **THEN** the admin sees a one-time password once and the tutor can sign in with it
