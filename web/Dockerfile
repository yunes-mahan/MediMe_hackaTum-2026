# Interview Prep web image (Next.js standalone server).
# The NEXT_PUBLIC_* values are written into the browser code at build time,
# so each environment gets its own build (see docs/containers.md).
# Build: podman build -t interview-web --build-arg NEXT_PUBLIC_API_URL=... ./web

# ---------- build ----------
FROM node:22-slim AS build
ENV NEXT_TELEMETRY_DISABLED=1
# pnpm at the version pinned in package.json ("packageManager").
RUN corepack enable
WORKDIR /app
# Dependencies first: this layer is reused until the lock file changes.
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
RUN pnpm install --frozen-lockfile
COPY . .
# Not secrets: addresses and IDs the browser sees anyway.
ARG NEXT_PUBLIC_API_URL
ARG NEXT_PUBLIC_AUTH_TENANT_ID
ARG NEXT_PUBLIC_AUTH_TENANT_SUBDOMAIN
ARG NEXT_PUBLIC_AUTH_WEB_CLIENT_ID
ARG NEXT_PUBLIC_AUTH_API_CLIENT_ID
RUN test -n "$NEXT_PUBLIC_API_URL" || (echo "NEXT_PUBLIC_API_URL build argument is missing" && exit 1)
RUN pnpm build

# ---------- runtime: only the standalone server and static files ----------
FROM node:22-slim AS runtime
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    HOSTNAME=0.0.0.0 \
    PORT=3000
WORKDIR /app
# Files belong to root (read-only for the app); only the cache folder is writable.
COPY --from=build /app/public ./public
COPY --from=build /app/.next/standalone ./
COPY --from=build /app/.next/static ./.next/static
RUN mkdir -p .next/cache && chown node:node .next/cache
# Built-in non-root user of the Node image.
USER node
EXPOSE 3000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD ["node", "-e", "fetch('http://127.0.0.1:3000/').then(r => process.exit(r.ok ? 0 : 1)).catch(() => process.exit(1))"]
CMD ["node", "server.js"]
