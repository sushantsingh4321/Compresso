# Development setup

## Prerequisites
- Node.js ≥ 20.9 (developed on 26) and npm
- [uv](https://docs.astral.sh/uv/) — installs Python 3.12 for the API automatically
- PostgreSQL 15+ — via `docker compose up -d postgres`, Homebrew, or any reachable instance

## Install
```bash
npm install
cd apps/api && uv sync
```

## Configure
Copy `.env.example` values into `apps/api/.env` (API) and export `COMPRESSO_API_ORIGIN` for the
web app if the API is not on `http://127.0.0.1:8000`. Defaults work for local development.

## Database
```bash
cd apps/api
uv run alembic upgrade head                       # apply migrations
uv run alembic revision --autogenerate -m "…"     # after changing models; review the file
```

Without PostgreSQL you can run the stack on SQLite for a quick look:
```bash
export COMPRESSO_DATABASE_URL=sqlite+aiosqlite:///./dev.db
```
PostgreSQL remains the supported database; CI verifies migrations against it.

## Run
```bash
cd apps/api && uv run uvicorn app.main:app --reload --port 8000
npm run dev:web     # from the repo root → http://localhost:3000
```

## Administrator access

Sign up in the web app, then grant yourself admin rights from `apps/api` (same
`COMPRESSO_DATABASE_URL` as the API):

```bash
uv run python -m scripts.set_admin you@example.com          # grant
uv run python -m scripts.set_admin you@example.com --revoke # remove
```

**Administration** then appears in the workspace navigation.

## Tests
- API: `cd apps/api && uv run pytest` (SQLite per test, no external services)
- Web unit: `npm run test:web`
- E2E: start both servers, then `cd apps/web && npx playwright test`.
  Raise the auth rate limit for repeated runs: `COMPRESSO_AUTH_RATE_LIMIT_ATTEMPTS=1000`.
  Export the API's `COMPRESSO_DATABASE_URL` in the Playwright shell too, or the admin test is
  skipped (it grants admin rights with `scripts.set_admin`).
