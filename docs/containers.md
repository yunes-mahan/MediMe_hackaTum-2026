# Containers

The API and the web app each have a container image. Locally they run with
`compose.yaml`, to check the images before they go to Azure. Day-to-day
development stays with `uv run uvicorn …` and `pnpm dev`.

## What is where

| File | Builds |
|---|---|
| `api/Dockerfile` | API image. Targets: `runtime` (default, for Azure: no Azure CLI, uses its managed identity) and `local` (runtime + Azure CLI, for compose) |
| `web/Dockerfile` | Web image (Next.js standalone server). The `NEXT_PUBLIC_*` values are written in at build time |
| `api/.dockerignore`, `web/.dockerignore` | Keep `.env`, `node_modules`, `.venv`, tests and caches out of the images |
| `compose.yaml` | Runs both locally: ports 8000 and 3000, your `az login` mounted into the API |

Both images run as a non-root user (`app` UID 10001, `node` UID 1000) and
cannot change their own code. No secret is in an image: the API reads its
secrets from Key Vault at start (docs/secrets.md).

## Before the first run

- Podman Desktop with a running Podman machine (rootless) and the Compose extension.
  Docker works the same: replace `podman compose` with `docker compose`.
- `az login` (the API container uses your sign-in for Key Vault, Azure OpenAI,
  Storage and email).
- Stop `uvicorn` and `pnpm dev`: the containers need ports 8000 and 3000.

## Run

From the repo root:

```bash
podman compose --env-file web/.env.local up --build     # build and start; Ctrl+C stops
podman compose --env-file web/.env.local up -d --build  # same, in the background
podman compose --env-file web/.env.local ps             # status (api should be "healthy")
podman compose --env-file web/.env.local logs -f api    # follow the API log
podman compose --env-file web/.env.local down           # stop and remove the containers
```

`--env-file web/.env.local` supplies the web build values (API address, sign-in
IDs); none of them is secret. The web container starts once the API reports
healthy. Open http://localhost:3000.

## Build a single image

```bash
podman build -t interview-api ./api                      # API for Azure (runtime target)
podman build --target local -t interview-api:local ./api # API with Azure CLI (local only)
podman build -t interview-web \
  --build-arg NEXT_PUBLIC_API_URL=http://localhost:8000 \
  --build-arg NEXT_PUBLIC_AUTH_TENANT_ID=... \
  --build-arg NEXT_PUBLIC_AUTH_TENANT_SUBDOMAIN=... \
  --build-arg NEXT_PUBLIC_AUTH_WEB_CLIENT_ID=... \
  --build-arg NEXT_PUBLIC_AUTH_API_CLIENT_ID=... \
  ./web
```

In Podman Desktop: Images → Build, pick the Dockerfile, the folder (`api` or
`web`) and a name.

## Checks

```bash
podman images                                                  # sizes (runtime API ~350 MB, web ~300 MB)
podman run --rm --entrypoint id localhost/interview-api:local  # not root
podman run --rm --entrypoint sh localhost/interview-web:local -c 'find / -name ".env*" -not -path "/proc/*"'  # prints nothing
```

## Common problems

| Problem | Cause and fix |
|---|---|
| `address already in use` on 3000 or 8000 | `pnpm dev` or `uvicorn` is still running. Stop it, then `up` again |
| API stops with "Could not sign in to Key Vault" | `az login` expired. Run `az login`, then `up` again |
| Changed a `NEXT_PUBLIC_*` value, browser still uses the old one | It is fixed at build time: `up --build` |
| `podman: command not found` in a script | Podman lives in `/opt/podman/bin`; open a new terminal or add it to `PATH` |
| Warning "HEALTHCHECK is not supported for OCI image format" | Podman ignores Dockerfile health checks in its default format; `compose.yaml` defines them, and Azure uses its own probes |

## For Azure (next step)

The Mac builds `linux/arm64` images; Azure Container Apps needs `linux/amd64`.
Images for Azure are built with `--platform linux/amd64` (or in CI) from the
default `runtime` target, and the web image with the Azure environment's
`NEXT_PUBLIC_*` values.
