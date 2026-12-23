# Architecture overview

## Request path

```
Browser ──► Next.js (apps/web) ──/api/* rewrite──► FastAPI (apps/api) ──► PostgreSQL
              │ proxy.ts: optimistic redirect for /workspace/* when no session cookie
```

The browser only ever talks to the web origin. `next.config.ts` rewrites `/api/*` to the
FastAPI service (`COMPRESSO_API_ORIGIN`). Consequences:

- The session cookie is first-party and `SameSite=Lax`; the API needs no CORS policy at all.
- `/api/docs` and `/api/openapi.json` are served through the same origin.

## Decisions (Phase 0)

### ADR-001 — Server-side sessions owned by the API
Opaque 256-bit tokens in an `HttpOnly`, `SameSite=Lax` cookie (`Secure` outside development).
The database stores only `HMAC-SHA256(COMPRESSO_SESSION_SECRET, token)`, so a database leak does
not yield usable sessions. Sessions are revocable (logout sets `revoked_at`) and expire after
`COMPRESSO_SESSION_TTL_HOURS`. Chosen over JWTs because revocation and suspension must take
effect immediately.

### ADR-002 — CSRF defence: SameSite + Origin verification
`OriginCheckMiddleware` rejects any non-GET request that carries the session cookie unless its
`Origin` (or `Referer`) is in `COMPRESSO_ALLOWED_ORIGINS`. Requests without the cookie (future
API-key clients) are unaffected.

### ADR-003 — Client-rendered workspace
With Next.js `cacheComponents`, reading cookies on the server forces Suspense boundaries around
every session read. In Phase 0 the workspace reads the session client-side via TanStack Query
(`GET /api/v1/auth/me`); every page is a static shell. `proxy.ts` only redirects visitors who have
no cookie. **Authorization is enforced by the API on every request**, never by the web tier.

### ADR-004 — Contracts generated from the implementation
`packages/shared-contracts/src/openapi.ts` is generated from FastAPI's OpenAPI output. CI
regenerates it and fails on any diff, so the web app cannot drift from the API, and no endpoint
is documented that does not exist.

### ADR-005 — Honest placeholders
Capabilities from later phases render `NotYetBuilt` with the phase from `lib/roadmap.ts`. No
sample numbers, simulated results or look-alike disabled UIs. The editor shows real character,
word and line counts (computed with `Intl.Segmenter`); token counts say “needs tokenizer” until
Phase 1 provides real ones.

### ADR-006 — Portable schema
Models use SQLAlchemy's generic `Uuid`, `DateTime(timezone=True)` and named enums so the same
Alembic history runs on PostgreSQL (production, CI) and SQLite (fast unit tests). CI applies the
migrations to real PostgreSQL (up, down, up, `alembic check`).

### ADR-007 — Tokenization: official tokenizers only, labelled by provenance
Each model maps to the tokenizer its provider publishes (see
[tokenizer-support.md](tokenizer-support.md)). Results carry a `count_kind`
(`exact_local`, `provider_reported`, `estimated`), and boundaries are only returned when
the token bytes provably reassemble the input. One model failing never fails a multi-model
request: each result has its own `status`.

### ADR-008 — Third-party counting needs explicit user action
Local tokenizers run automatically as the user types. Provider-reported counts (Claude)
send text to the provider, so they run only after the user asks, and the UI says where the
text goes.

### ADR-009 — Optimization suggests edits; it never silently rewrites
The optimizer returns independent edits against the original, each with a reason, its
measured token savings and the result of checking it, and the user accepts or rejects
each one. Rule edits that save no tokens with the chosen tokenizer, or that change
critical information in their sentence, are dropped. A Claude rewrite is treated as a
proposal: it is split into edits, checked deterministically, reviewed for meaning by a
second call, and never recommended if any part fails. Deterministic checks are labelled
as pattern matching, not proof of equivalence. Details: `optimization.md`.

### ADR-010 — Provider sign-in never links to an existing account by email
An OAuth identity whose email matches an existing account is refused with
`account_exists` instead of being merged. Linking happens only while signed in. A
compromised or misconfigured provider account therefore cannot take over a password
account. Details: `workspace-data.md`.

### ADR-011 — Retention is enforced on read and by a scheduled purge
Results past the workspace's retention period are deleted when the setting changes and on
every read path that could show them (history, a result, privacy settings, export), so
they are never displayed after expiry. Since Phase 7, `scripts.maintenance` also deletes
them (with expired sessions and old API usage) daily as a scheduled ECS task, so expired
rows don't wait for the next read.

### ADR-012 — API keys reuse the product endpoints, not a separate API
The endpoints that analyse, optimize, verify and compare accept either a session or an
API key through one `Principal` dependency, so the web app and the public API cannot drift.
Everything that manages the account (keys, usage, history, projects, privacy) stays
session-only, so a leaked key cannot create keys, read saved texts or delete the account.
Usage is recorded by an ASGI middleware after the response and holds metadata only.
Details: `docs/api/public-api.md`.

### ADR-013 — No billing until a payment provider is chosen
Plans exist as monthly limits enforced by metering, but nothing is charged: a payment
integration needs a provider account and prices, which are business decisions not yet
made. The UI says payments are not set up and plans are changed by an administrator,
instead of showing prices or an upgrade button that does nothing. Details:
`plans-and-admin.md`.

### ADR-014 — One Terraform root per environment, deploys outside Terraform
`infrastructure/terraform` is applied once per environment (separate state keys) and owns
the long-lived resources. ECS services ignore task-definition changes, and each deploy
registers new revisions and runs migrations first (`infrastructure/aws/deploy.sh`), so a
deploy never needs Terraform credentials or state access. Generated secrets use ephemeral
values and write-only arguments and never enter state. Details: `docs/deployment/`.

## Data model (Phase 0)

| Table | Purpose |
| --- | --- |
| `users` | Email (lower-cased, unique), Argon2id `password_hash` (nullable for OAuth-only users), status, `is_admin` (Phase 6) |
| `oauth_accounts` | Google/GitHub identities (unique `provider + provider_user_id`), linked by OAuth sign-in |
| `workspaces` | One `personal` workspace created at signup; `plan` (Phase 6); `history_retention_days` (null = keep) |
| `projects` | Named groups of saved results, unique name per workspace (Phase 4) |
| `api_keys` | Developer keys: HMAC of the secret, display prefix, expiry, last use, revocation (Phase 5) |
| `usage_counters` | Uses per workspace, UTC month and metric; enforced against plan limits (Phase 6) |
| `audit_events` | Administrative changes with ids and old/new values (Phase 6) |
| `api_usage` | One metadata row per API-key request (method, route, status, duration, size); 90-day retention (Phase 5) |
| `optimization_runs` | Saved results with server-recounted tokens (Phase 3); nullable `project_id` (`SET NULL`) |
| `user_sessions` | Hashed browser-session tokens with expiry and revocation |

## Error schema

Every non-2xx response from the API has the same shape:

```json
{ "error": { "code": "invalid_credentials", "message": "…", "details": null, "request_id": "…" } }
```

`request_id` matches the `X-Request-ID` response header and the API's structured log line.
