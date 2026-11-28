# Sign-in setup (Microsoft Entra External ID)

The app's accounts live in a separate Entra External ID tenant: the tool's own
user database, run by Microsoft. It is separate from the Reply directory, so
test accounts can only sign in to this app. These steps were done once in the
portal; they are written down so the setup can be repeated (e.g. for prod).

| What | Value (dev) |
|---|---|
| Tenant | `Interview Prep`, id `7b95c58e-cf50-425a-a246-2a646c1f3864` |
| Domain | `interviewprepym.onmicrosoft.com` |
| Sign-in host | `interviewprepym.ciamlogin.com` |
| Location | Europe (cannot be changed later) |
| API app registration | `Interview Prep API`, client id `c33ab9fc-5e2b-4be8-b2c3-4afeb97d379d` |
| Web app registration | `Interview Prep Web` (SPA), client id `a235b862-308a-472f-95d8-9dcf6140aff2` |
| User flow | `signin`, id `dbf664c7-1fb9-4539-9de1-c131b9b8f640` |

None of these values are secrets.

## 1. Create the tenant (portal only)

1. https://entra.microsoft.com, signed in with your work account.
2. Entra ID → Overview → Manage tenants → + Create → **External** → Continue.
3. Basics: tenant name, domain name (part of the sign-in address, permanent),
   location **Europe** (where accounts are stored, permanent).
4. Subscription: the project subscription, resource group `rg-interview-prep-dev`
   (the tenant appears there and is billed through it).
5. Review + create. Takes a few minutes.

The `azurerm` Terraform provider cannot create this tenant; the `azapi`
provider could through a preview API, which is not worth it for a one-time step.

## 2. Register the API

In the new tenant (top right shows "Interview Prep"):

1. Entra ID → App registrations → + New registration: name `Interview Prep API`,
   "Accounts in this organizational directory only", no redirect URI.
2. Expose an API → Application ID URI → Add (keep `api://<client id>`).
3. + Add a scope: `access_as_user`, Admins only, enabled.
4. API permissions → + Add a permission → Microsoft Graph → Application
   permissions → `User.ReadWrite.All` → Add → Grant admin consent. The API uses
   it to create, disable and delete accounts in this tenant only.
5. Certificates & secrets → Certificates → Upload certificate: the public
   `graph-api-cert` from Key Vault (docs/secrets.md, "The Graph certificate").
   No client secret and no federated credential: neither works here (a secret
   is a copyable password; a managed identity from the home tenant is refused).

## 3. Register the web app

1. + New registration: name `Interview Prep Web`, this directory only,
   redirect URI type **Single-page application (SPA)**, `http://localhost:3000`.
   Add the online address here when the app is deployed.
2. API permissions → + Add a permission → APIs my organization uses →
   Interview Prep API → Delegated → `access_as_user` → Add.
3. Grant admin consent for Interview Prep.

A SPA registration has no secret: a browser cannot keep one.

## 4. Sign-in flow

1. Entra ID → External Identities → User flows → + New user flow: name `signin`,
   identity provider **Email with password**, attribute Display Name.
2. Open the flow → Applications → + Add application → Interview Prep Web.
3. Authentication methods → Policies → **Email OTP** → enable for all users
   (needed for "Forgot password").
4. Company branding → Default sign-in experience → Sign-in form →
   **Show self-service password reset**.

### Switch off self sign-up (no portal setting; Microsoft Graph)

Only accounts an admin created may sign in. With a terminal signed in to the
tenant (`az login --tenant <tenant id> --allow-no-subscriptions`):

```bash
az rest --method GET --url "https://graph.microsoft.com/v1.0/identity/authenticationEventsFlows"
az rest --method PATCH \
  --url "https://graph.microsoft.com/v1.0/identity/authenticationEventsFlows/<flow id>" \
  --headers "Content-Type=application/json" \
  --body '{"@odata.type":"#microsoft.graph.externalUsersSelfServiceSignUpEventsFlow","onInteractiveAuthFlowStart":{"@odata.type":"#microsoft.graph.onInteractiveAuthFlowStartExternalUsersSelfServiceSignUp","isSignUpAllowed":false}}'
```

Afterwards switch the CLI back to the project subscription
(`az account set --subscription <project subscription id>`), or the API loses
access to Azure OpenAI.

## 5. How accounts get their first password

Accounts are created through Microsoft Graph (the portal's "Create new user"
form cannot create email sign-in accounts). Graph requires a password, so a
random placeholder is generated and discarded: nobody knows it. The invited
person opens the invitation link and sets their own password with
**Forgot password?**, confirming a code sent to their email.

Verified on 2026-11-02 with a test account: no "create account" option on the
sign-in page, the code arrived, the new password was accepted, and the page
returned to `http://localhost:3000`.

The invitation link is the normal sign-in address with `login_hint=<email>`.
It opens the password screen with the email already filled in and
"Forgot password?" right there, so setting the first password is one click
away. There is no documented link that opens the reset step itself.

## 6. Permissions

Signing in only gets someone into the app (practice, interviews, history,
contributing). Everything in the admin area needs a permission, set per
account in Admin → Accounts (checkboxes when adding a person, "Permissions"
on an existing account):

| Permission | Allows | Per company? |
|---|---|---|
| Add videos | Upload tip videos | yes |
| Remove videos | Remove videos, replace their preview | yes |
| Edit knowledge | Edit questions, companies, roles, Good to know, grouping | yes |
| Delete knowledge | Delete questions, companies, roles, Good to know | yes |
| Manage accounts | Invite, disable, remove, set permissions, see Activity | no |
| Maintenance | Admin → Maintenance | no |

- "Per company": the permission can be given for all companies or only for
  chosen ones; then it applies only to that company's items. General videos
  need the permission for all companies.
- Presets fill the boxes: User (none), Editor (Add videos and Edit knowledge),
  Admin (everything). Every box can still be changed.
- The API checks the permission on every request, so a change applies at once.
- Nobody can take Manage accounts from themselves, and the last account with
  it cannot lose it, be disabled or be removed.
- Admin → Activity (Manage accounts only) shows who changed what, kept a year.

The first account is created with every permission:

```bash
cd api && uv run python -m scripts.create_admin --name "Your Name" --email you@example.com
```

Accounts created before permissions existed: run
`uv run python -m scripts.migrations.m009_permissions` (dry run), then with
`--apply`. Former admins get everything, users nothing.
