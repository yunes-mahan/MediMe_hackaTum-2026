# api-access-control Specification

## Purpose

Makes sure every request to the API comes from a signed-in, active user, that account management is limited to admins, and that the app records the real user instead of a placeholder.

## Requirements

### Requirement: Every API request needs a valid sign-in
Every API endpoint except the health check SHALL require a valid access token issued by the app's sign-in tenant for this API. Requests without a token, with an expired token, a token for another application or another tenant, or an invalid signature MUST be rejected with 401 and no data.

#### Scenario: No token
- **WHEN** a request to `/practice/companies` has no Authorization header
- **THEN** the API answers 401

#### Scenario: Token for another app
- **WHEN** a request carries a valid token whose audience is a different application
- **THEN** the API answers 401

#### Scenario: Health check
- **WHEN** a request to `/health` has no token
- **THEN** the API answers as before

### Requirement: Only known, active accounts are allowed
A valid token SHALL only be accepted if it belongs to an account the app knows and that is not disabled or removed. Otherwise the API MUST answer 403.

#### Scenario: Disabled account with a still-valid token
- **WHEN** a user whose account was disabled sends a request with a token issued before
- **THEN** the API answers 403

#### Scenario: First request after setting the password
- **WHEN** an invited user makes their first request after signing in
- **THEN** the request is allowed and the account's status becomes "active" with the time of sign-in recorded

### Requirement: Account management is admin-only
The account management endpoints SHALL only be usable by accounts with the admin role; other users MUST get 403. The role SHALL be read from the app's own account record on each request, so a role change takes effect immediately.

#### Scenario: Normal user calls an admin endpoint
- **WHEN** a user with role "user" requests the account list
- **THEN** the API answers 403

#### Scenario: Role changed while signed in
- **WHEN** an admin changes another admin to "user" while that person is signed in
- **THEN** that person's next admin request is answered with 403

### Requirement: The signed-in user is recorded on what they create
Interview sessions, contributions (companies, roles, questions, reports, tips) and web research jobs SHALL record the signed-in user's account id instead of the placeholder "dev-user".

#### Scenario: Starting an interview
- **WHEN** Anna starts an interview
- **THEN** the session records Anna's account id

### Requirement: Question images require sign-in
Question images SHALL only be served to signed-in active users; the app MUST load them with the user's sign-in rather than as public links.

#### Scenario: Image link opened without sign-in
- **WHEN** someone opens an image address without a token
- **THEN** the API answers 401 and no image is returned
