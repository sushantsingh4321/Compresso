# Compresso

**Same Meaning. Fewer Tokens.**

Compresso shows how tokenizers split text, finds expressions that cost more tokens than they
need to, and rewrites them only when the meaning is verified to survive.

> **Status:** Phase 0 (foundation, accounts, workspace), Phase 1 (tokenization engine and
> token microscope), Phase 2 (text and prompt optimization with verification), Phase 3
> (model and cost comparison, saved history, overview metrics) and Phase 4 (document upload,
> saved projects, retention/export/account deletion, Google and GitHub sign-in) and Phase 5
> (API keys, the [public API](docs/api/public-api.md), usage) and Phase 6 (plan limits with
> monthly metering, administration with an audit log) are built. Billing is not: there are
> no prices or payments, and an administrator assigns plans. Phase 7 adds AWS
> infrastructure as Terraform, CI/CD and security/load testing; it passes validation but
> has **not been applied to an AWS account yet** ([deployment](docs/deployment/README.md)).
> Phase 8 adds the [private beta](docs/architecture/private-beta.md): invite-only signups,
> feedback and result ratings, savings measured on real requests (counts only), a labelled
> evaluation of the meaning check, error pages and a getting-started checklist.
> Phase 9 prepares the public launch: the [documentation centre](docs/README.md) (also at
> `/docs` in the web app), Pricing (plan limits; nothing is for sale), Privacy and Support
> pages, error tracking for server and browser errors, and an admin Operations view with
> health checks and per-route latency. See the [launch checklist](docs/operations/launch-checklist.md)
> for what is still to decide (payments, password reset, terms of service).
> Provider sign-in needs `COMPRESSO_OAUTH_*` credentials; without them it is shown as not configured.
> Claude rewrites, meaning review and exact Claude token counts need an Anthropic key: either
> the user's own, added in Settings ([provider keys](docs/security/provider-keys.md), needs
> `COMPRESSO_CREDENTIALS_SECRET` on the server), or the server's `COMPRESSO_ANTHROPIC_API_KEY`.
> Without one the UI says a key is needed. Later phases are **not built yet**, and the UI says so wherever they would appear. See
> [docs/architecture/overview.md](docs/architecture/overview.md),
> [optimization](docs/architecture/optimization.md),
> [comparison and history](docs/architecture/comparison-and-history.md),
> [documents, projects, privacy and sign-in](docs/architecture/workspace-data.md),
> [plans and administration](docs/architecture/plans-and-admin.md),
> [private beta](docs/architecture/private-beta.md) and the
> [tokenizer support matrix](docs/architecture/tokenizer-support.md).

## Repository

```
apps/
  api/        FastAPI · SQLAlchemy 2 (async) · Alembic · Pydantic v2   (Python 3.12, uv)
  web/        Next.js 16 App Router · React 19 · Tailwind 4 · TanStack Query · Zustand
packages/
  shared-contracts/   TypeScript types generated from the API's OpenAPI schema
infrastructure/       Dockerfiles (Terraform/AWS arrive in Phase 7)
docs/                 Architecture, development, security, deployment
```

## Quick start

Requirements: Node ≥ 20.9, [uv](https://docs.astral.sh/uv/), and PostgreSQL (or Docker).

```bash
npm install                                  # web + shared packages
(cd apps/api && uv sync)                     # API (installs Python 3.12 if needed)

docker compose up -d postgres                # or point COMPRESSO_DATABASE_URL at your own
(cd apps/api && uv run alembic upgrade head)
(cd apps/api && uv run python -m scripts.fetch_tokenizers)   # tokenizer files (~40 MB)

(cd apps/api && uv run uvicorn app.main:app --reload --port 8000)   # terminal 1
npm run dev:web                                                    # terminal 2
```

Open http://localhost:3000. API docs generated from the code: http://localhost:3000/api/docs.

Full instructions: [docs/development/setup.md](docs/development/setup.md).

## Checks

| What | Command |
| --- | --- |
| API lint / format / types | `cd apps/api && uv run ruff check . && uv run ruff format --check . && uv run mypy app` |
| API tests | `cd apps/api && uv run pytest` |
| Web types / lint / unit tests | `npm run typecheck && npm run lint && npm run test:web` |
| Web build | `npm run build:web` |
| End-to-end (needs both servers running) | `cd apps/web && npx playwright test` |
| Regenerate API types | `npm run generate -w @compresso/shared-contracts` |
