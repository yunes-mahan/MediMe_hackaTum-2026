# Interview Prep API image. Targets:
#   runtime (default) - what runs in Azure: no Azure CLI, signs in with its managed identity
#   local             - runtime + Azure CLI, for compose with the developer's mounted az login
# Build: podman build -t interview-api ./api    (see docs/containers.md)

# ---------- build: install dependencies from the lock file ----------
FROM python:3.12-slim AS build
COPY --from=ghcr.io/astral-sh/uv:0.13.5 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never
WORKDIR /app
# Dependencies first: this layer is reused until pyproject.toml or uv.lock change.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

# ---------- runtime: only the virtual environment and the code ----------
FROM python:3.12-slim AS runtime
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/app/.venv/bin:$PATH"
# Fixed non-root user; owns nothing in /app (code is read-only for it).
RUN groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid app --create-home --home-dir /home/app app
WORKDIR /app
COPY --from=build /app/.venv /app/.venv
COPY app ./app
COPY scripts ./scripts
USER app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD ["python", "-c", "import urllib.request,sys; sys.exit(urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4).status != 200)"]
# --proxy-headers: Container Apps terminates HTTPS in front of the app.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]

# ---------- local: runtime + Azure CLI for the developer's az login (never deployed) ----------
FROM runtime AS local
USER root
RUN python -m venv /opt/azure-cli \
    && /opt/azure-cli/bin/pip install --no-cache-dir azure-cli==2.91.0 \
    && ln -s /opt/azure-cli/bin/az /usr/local/bin/az
USER app

# Default target when none is given: the image for Azure.
FROM runtime
