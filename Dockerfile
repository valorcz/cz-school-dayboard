# Stage 1: Build the Svelte static dashboard
FROM --platform=$BUILDPLATFORM oven/bun:1-alpine AS web-builder
WORKDIR /web
COPY web/package.json web/bun.lock ./
RUN bun install --frozen-lockfile
COPY web/ ./
RUN bun run build -- --outDir /web-dist

# Stage 2: Install Python package and locked dependencies with uv
FROM python:3.12-slim AS python-builder
COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /usr/local/bin/uv
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy
COPY pyproject.toml uv.lock ./
COPY src/ ./src/
RUN uv sync --frozen --no-dev --no-editable

# Stage 3: Minimal runtime image
FROM python:3.12-slim AS runtime
RUN apt-get update \
    && apt-get install -y --no-install-recommends tzdata ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 1000 app \
    && useradd --uid 1000 --gid 1000 --create-home --shell /usr/sbin/nologin app \
    && mkdir -p /data \
    && chown -R app:app /data

WORKDIR /app
COPY --from=python-builder /app/.venv /app/.venv
COPY --from=web-builder /web-dist /app/web-dist

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED="1" \
    TZ="Europe/Prague" \
    EDOOKIT_DATA_DIR="/data" \
    EDOOKIT_SESSION_FILE="/data/session.json" \
    EDOOKIT_STATIC_DIR="/app/web-dist" \
    EDOOKIT_HOST="0.0.0.0" \
    EDOOKIT_PORT="8000" \
    EDOOKIT_SYNC_INTERVAL_MINUTES="60" \
    EDOOKIT_WEATHER_INTERVAL_MINUTES="30" \
    EDOOKIT_MAX_MESSAGES="10" \
    EDOOKIT_BACKFILL_ON_FIRST_RUN="true" \
    EDOOKIT_BACKFILL_WEEKS="52"

USER app
EXPOSE 8000
VOLUME ["/data"]

HEALTHCHECK --interval=60s --timeout=5s --start-period=15s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=3)"]

ENTRYPOINT ["edookit-client"]
CMD ["serve"]
