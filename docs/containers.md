# Containers

Everything runs locally with `compose.yaml`: Neo4j, the API and the web app.
No cloud account is needed except an OpenAI API key for the AI features.

| Service | What | Address |
|---|---|---|
| `neo4j` | Neo4j 5 Community, data in the volume `neo4j-data` | http://localhost:7474 (Browser), bolt://localhost:7687 |
| `setup` | One-shot: constraints, indexes, seed data (`scripts.setup_schema`), on every start | |
| `api` | FastAPI, files in the volume `files` | http://localhost:8001 |
| `web` | Next.js | http://localhost:3000 |

The API is on 8001 because other local projects often use 8000.

## First run

```bash
cp api/.env.example api/.env
# In api/.env: set NEO4J_PASSWORD, FILE_LINK_SECRET and AUTH_SECRET
# (random, 32+ characters each), and OPENAI_API_KEY when you have it.
podman compose up --build -d
open http://localhost:3000
```

Register: the first account becomes admin. Later accounts choose student or
tutor; admins can change roles and add people with a one-time password
(Admin, Accounts). Forgotten password: an admin sets a new one-time password.
From the command line: `podman compose exec api python -m scripts.create_admin --name "..." --email ...`.

## Everyday commands

```bash
podman compose up -d             # start (add --build after code changes)
podman compose ps                # status; api should be "healthy"
podman compose logs -f api       # follow the API log
podman compose up -d --force-recreate api   # after changing api/.env
podman compose down              # stop; data and files stay
podman compose down -v           # stop and DELETE the database and files
```

The OpenAI key: easiest in the app, Manage → AI key (admins). It is tested
with OpenAI, stored encrypted in the files volume and used at once; it wins
over `OPENAI_API_KEY` in `api/.env`. If you use `api/.env` instead, run
`podman compose up -d --force-recreate api` after changing it. Check either
with `podman compose exec api python -m scripts.ping_openai`.

## Secrets

Only in `api/.env`, which git ignores and the images never contain:
`NEO4J_PASSWORD`, `FILE_LINK_SECRET`, `AUTH_SECRET`, `OPENAI_API_KEY`. A key set
in Manage → AI key is stored encrypted (AES-GCM, key derived from
`AUTH_SECRET`) in `.secrets/` of the files volume, which is never served;
changing `AUTH_SECRET` makes it unreadable, so set it again then. The Neo4j container
reads `NEO4J_PASSWORD` from the same file; Neo4j uses it only when the database
is first created.

## Running the API or web outside a container

Keep `neo4j` running in compose, stop the `api` / `web` container, then:

```bash
cd api && uv run uvicorn app.main:app --reload --port 8001
cd web && NEXT_PUBLIC_API_URL=http://localhost:8001 ./node_modules/.bin/next dev
```

Files then go to `api/data/files` (ignored by git).
