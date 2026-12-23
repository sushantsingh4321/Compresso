# syntax=docker/dockerfile:1.7
FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
WORKDIR /app
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

FROM base AS deps
COPY apps/api/pyproject.toml apps/api/uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen --no-dev --no-install-project

FROM base AS runtime
RUN groupadd --system app && useradd --system --gid app --home /app app
COPY --from=deps /app/.venv /app/.venv
COPY apps/api/app ./app
COPY apps/api/alembic ./alembic
COPY apps/api/alembic.ini ./
COPY apps/api/scripts ./scripts
ENV PATH="/app/.venv/bin:$PATH" \
    COMPRESSO_TOKENIZER_CACHE_DIR=/app/.cache/compresso \
    COMPRESSO_TOKENIZER_AUTO_DOWNLOAD=false
# Bake public tokenizers into the image so requests never download at runtime.
# Gated Llama tokenizers: build with --secret id=hf_token and FETCH_GATED=1.
ARG FETCH_GATED=0
RUN --mount=type=secret,id=hf_token,required=false \
    if [ "$FETCH_GATED" = "1" ]; then export HF_TOKEN="$(cat /run/secrets/hf_token)"; GATED=--gated; fi; \
    python -m scripts.fetch_tokenizers $GATED && chown -R app:app /app/.cache
USER app
EXPOSE 8000
# FORWARDED_ALLOW_IPS must list the proxies in front of the API (set per environment).
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips=${FORWARDED_ALLOW_IPS:-127.0.0.1}"]
