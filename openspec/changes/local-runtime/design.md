## Context

The interview app was built for Azure (Key Vault, Azure OpenAI with managed
identity, Blob Storage with user delegation SAS, Entra External ID, Graph,
Communication Services). The patient app runs only on the developer's Mac with
Podman.

## Decisions

- **Three containers, one command.** `podman compose up --build` starts
  `neo4j` (5 Community: the vector index is all the code needs), `api` and
  `web`. A one-shot `setup` service runs `scripts.setup_schema` before the API
  starts. API on host port 8001 (8000 is taken on this Mac by other projects);
  Neo4j on 7474/7687 for the browser and for running the API outside a
  container (`uv run uvicorn`).
- **Secrets only from `.env`.** `api/.env` holds `NEO4J_PASSWORD`,
  `OPENAI_API_KEY` and `FILE_LINK_SECRET`. Compose passes `NEO4J_PASSWORD` to
  the Neo4j container from the same file. No vault: there is nothing to
  protect beyond a laptop, and a vault would need a cloud account.
- **One OpenAI client.** `AsyncOpenAI(api_key=...)` replaces both Azure
  clients. Model names stay settings, named after their job, with fallbacks as
  before (empty extraction model = feedback model). `OPENAI_BASE_URL` is
  optional for a proxy. Realtime: `POST {base}/realtime/client_secrets` with the
  key, browser connects to `{base}/realtime/calls`; payload unchanged.
- **Local files with signed links.** `file_store` keeps files under
  `FILES_DIR/<area>/<name>` with a small `.meta` file for the content type.
  Names are checked against a pattern per area and must resolve inside the
  root. Links are `{API_PUBLIC_URL}/files/<area>/<name>?mode=r|w&exp=..&sig=..`,
  HMAC-SHA256 over area, name, mode and expiry with `FILE_LINK_SECRET`.
  `GET` serves with Range support (video seeking); `PUT` streams to a
  temporary file, enforces the area's size limit and renames on success. The
  `/files` router has no sign-in dependency: the signature is the permission,
  exactly like the SAS links before. Same expiry times as before.
- **Development user instead of a sign-in.** `DEV_USER=true` is only accepted
  with `APP_ENV=development` (checked at startup). `current_user` then
  creates/returns the account `dev-user` with every permission. The web app is
  built with `NEXT_PUBLIC_DEV_USER=true`, sends no token and shows the user's
  name without "Sign out". Without the flag the web app shows that sign-in
  comes with local accounts. Entra token checking stays in the code path for
  `DEV_USER=false` only until `local-accounts` replaces it.
- **Account endpoints that need Graph answer 503.** `accounts_graph` and
  `invitations` become small stubs that raise "not configured"; the existing
  503 handler turns that into a clear message. Role, permission and status
  changes stored in Neo4j keep working.

## Risks

- A leaked file link works until it expires (15 minutes to 2 hours), as before.
- No AI feature works until the real key is in `api/.env`; the API still starts
  with the placeholder so the rest can be tested.
