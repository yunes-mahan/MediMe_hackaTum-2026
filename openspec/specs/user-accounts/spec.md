# user-accounts Specification

## Purpose

Lets the maintainer control who can use the app: admins create accounts for people, who sign in with their own email and password, so the online version can be shared with testers safely.

## Requirements

### Requirement: Only admin-created accounts can sign in
The system SHALL only let people sign in with an account that an admin created. Self sign-up MUST NOT be offered.

#### Scenario: Unknown person opens the app
- **WHEN** someone without an account opens the app
- **THEN** they see the sign-in page with no option to create an account, and cannot reach any page or data of the app

#### Scenario: Sign-in with a valid account
- **WHEN** a person with an active account signs in with their email and password
- **THEN** they reach the app's start page and their name is shown in the header

### Requirement: First admin is created with a setup command
The system SHALL provide a one-time setup command that creates an admin account for a given name and email, using the same invitation flow as any other account. Running it for an email that already has an account MUST NOT create a second account.

#### Scenario: Setting up the first admin
- **WHEN** the maintainer runs the setup command with their name and email
- **THEN** an admin account is created and the invitation email with the set-password link is sent to that address

#### Scenario: Running the setup command twice
- **WHEN** the setup command is run again with the same email
- **THEN** no new account is created and the command reports that the account exists

### Requirement: Admins add accounts with an invitation link
An admin SHALL be able to add an account with name, email and role (admin or user). The person SHALL receive an invitation email with a link to set their password and a short explanation. No password MUST ever be sent by email, shown to the admin or stored by the app.

#### Scenario: Adding a colleague
- **WHEN** an admin adds "Anna Weber, anna@example.com, user"
- **THEN** the account exists with status "invited", Anna receives one email with the set-password link and no password, and the admin sees "Invitation sent"

#### Scenario: Email address already has an account
- **WHEN** an admin adds an email that already has an account
- **THEN** nothing is created and the admin is told the account exists

#### Scenario: Email cannot be sent
- **WHEN** the account is created but the invitation email fails
- **THEN** the admin is told the email failed and can use "Resend invitation"; the account stays "invited"

### Requirement: Invited people set their own password
Following the invitation link, the person SHALL set their own password on the sign-in page after confirming a code sent to their email address. Until then the account cannot be signed into. After the first sign-in, the account's status becomes "active".

#### Scenario: Setting the password from the invitation
- **WHEN** Anna opens the invitation link, confirms the code sent to her email and chooses a password
- **THEN** she reaches the app, and her account shows "active" to admins

#### Scenario: Invitation forwarded to someone else
- **WHEN** someone else opens Anna's forwarded invitation link
- **THEN** they cannot set a password, because the confirmation code is only sent to Anna's mailbox

### Requirement: Admins manage accounts
An admin SHALL be able to list all accounts (name, email, role, status, added by, last sign-in), resend an invitation (a new email with the set-password link), change the role, disable, enable and remove an account. An admin MUST NOT be able to disable, remove or demote their own account, so at least one admin always remains.

#### Scenario: Resending an invitation
- **WHEN** an admin clicks "Resend invitation" for an invited account
- **THEN** the person receives a new invitation email with the set-password link, and no password is changed or sent

#### Scenario: Disabling an account
- **WHEN** an admin disables Anna's account
- **THEN** Anna can no longer sign in, and requests with a token she still holds are rejected

#### Scenario: Removing an account
- **WHEN** an admin removes Anna's account
- **THEN** her sign-in account is deleted, she can no longer sign in, and what she contributed (questions, tips) stays in the question bank

#### Scenario: Admin tries to remove themselves
- **WHEN** an admin tries to disable, remove or demote their own account
- **THEN** the action is refused with a message

### Requirement: Users can sign out and reset a forgotten password
A signed-in user SHALL be able to sign out. The sign-in page SHALL offer "Forgot password", which lets the person set a new password after confirming a code sent to their email.

#### Scenario: Forgot password
- **WHEN** an active user clicks "Forgot password" and confirms the emailed code
- **THEN** they can set a new password and sign in with it

#### Scenario: Sign out
- **WHEN** a user clicks "Sign out"
- **THEN** they return to the sign-in page and the app's pages are no longer reachable without signing in again
