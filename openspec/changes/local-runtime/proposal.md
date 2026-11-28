## Why

The copied code only runs against Azure: the database password comes from
Key Vault, every AI call goes to Azure OpenAI with an Entra token, files live in
Blob Storage and every request needs an Entra sign-in. Nobody on the team can
start the app on a laptop, so no student or tutor can try a single patient
call. This change makes the whole app run locally with one command and only an
OpenAI API key.

## What Changes

- `compose.yaml` runs three containers: Neo4j 5 (data on a volume), the API
  (port 8001, because 8000 is often taken) and the web app (port 3000), plus a
  volume for uploaded files. The Neo4j schema is set up automatically.
- Settings and secrets come only from environment variables / `api/.env`.
  **BREAKING**: Key Vault support and `KEY_VAULT_URL` are removed.
- One OpenAI client with `OPENAI_API_KEY`. **BREAKING**: all `AZURE_OPENAI_*`
  settings become `OPENAI_*`; every model is its own setting
  (`OPENAI_MODEL_*`). The live call mints its browser token at
  `api.openai.com/v1/realtime/client_secrets`.
- Local file storage: question images, recordings and tip videos are files on
  a volume. The browser uploads and plays them through short-lived links the
  API signs itself (HMAC), as it did with Blob Storage links.
- Temporary development user: with `APP_ENV=development` and `DEV_USER=true`
  the API uses one fixed admin account without a token and the web app skips
  the Microsoft sign-in. With any other `APP_ENV` the API refuses to start
  when `DEV_USER` is on.
- Microsoft Graph account management, invitation emails (Azure Communication
  Services) and MSAL in the web app are removed; the admin endpoints that
  create or invite accounts answer 503 until `local-accounts`.
- Azure packages removed from the API and the web app; docs and tests updated.

## Out of scope

- Registration, login and roles (`local-accounts`).
- Any rename from interview to patient (later changes).
- Deployment anywhere other than the developer's machine.

## Impact

- API: `config.py`, a new `services/openai_client.py`, `services/file_store.py`
  and `routers/files.py`; storage services, realtime router, auth, accounts,
  maintenance; `pyproject.toml`, `uv.lock`, `Dockerfile`.
- Web: auth gate, user menu, welcome page, `lib/auth.ts`, `lib/api.ts`,
  upload helper, `package.json`, `Dockerfile`.
- Root: `compose.yaml`, `.env.example` files, `docs/`.
