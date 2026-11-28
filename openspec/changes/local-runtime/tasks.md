## 1. Backend: settings and secrets

- [x] 1.1 `config.py`: settings from env / `.env` only; OPENAI_* and storage settings; DEV_USER check
- [x] 1.2 `api/.env.example` with placeholders only; local `api/.env` (not committed)

## 2. Backend: OpenAI

- [x] 2.1 `services/openai_client.py` replaces `azure_openai.py`; all callers and scripts use it
- [x] 2.2 Model settings renamed in every service
- [x] 2.3 Realtime and transcription tokens minted at the OpenAI API

## 3. Backend: local files

- [x] 3.1 `services/file_store.py`: paths, meta, signed links
- [x] 3.2 `routers/files.py`: signed GET (with Range) and PUT
- [x] 3.3 Question images, recordings, tip videos and cleanup use the file store

## 4. Backend: development user and Azure removal

- [x] 4.1 `current_user` returns the development admin when DEV_USER is on
- [x] 4.2 Graph accounts, invitations and the certificate check replaced by stubs (503)
- [x] 4.3 Azure packages removed from `pyproject.toml` and `uv.lock`
- [x] 4.4 Tests adapted; `uv run pytest` passes

## 5. Frontend

- [x] 5.1 MSAL removed; development user mode in auth gate, user menu, welcome page, api client
- [x] 5.2 Upload helper without Azure headers
- [x] 5.3 `pnpm build` and lint pass

## 6. Infra

- [x] 6.1 `compose.yaml`: neo4j, setup, api, web, volumes, health checks
- [x] 6.2 API Dockerfile without the Azure CLI target; web Dockerfile with new build args
- [x] 6.3 `podman compose up --build` starts everything; API ready, web loads as the dev user

## 7. Docs and specs

- [x] 7.1 docs: containers, secrets, ai-models updated; deploy and auth-setup removed; README
- [x] 7.2 `openspec validate local-runtime` passes
- [ ] 7.3 User tests; then commit
