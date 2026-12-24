# API reference

The reference is generated from the running code: `/api/docs` (Swagger UI) and
`/api/openapi.json`. A snapshot is committed at `packages/shared-contracts/openapi.json`.

Endpoints in Phase 0: `GET /api/v1/health/live`, `GET /api/v1/health/ready`,
`POST /api/v1/auth/signup`, `POST /api/v1/auth/login`, `POST /api/v1/auth/logout`,
`GET /api/v1/auth/me`.

Phase 1 adds `GET /api/v1/models` (public: models, tokenizers, availability) and
`POST /api/v1/analyze` (signed-in users: per-model counts, tokens, word attribution,
expensive words, repeated phrases). Offsets are UTF-16 code units.

Phase 2 adds optimization and verification:

| Endpoint | Auth | Purpose |
|---|---|---|
| `GET /api/v1/optimize/capabilities` | public | Modes, levels with their rule counts, and whether Claude rewriting is configured. |
| `POST /api/v1/optimize/text` | signed in | Suggested edits for human-readable text. |
| `POST /api/v1/optimize/prompt` | signed in | Suggested edits for a prompt; code, examples, schemas, tags and variables are protected. |
| `POST /api/v1/verify` | signed in | Critical-information checks for any original/rewrite pair, exact token counts for both, and (opt-in) a Claude meaning review. |

`OptimizeRequest`: `text`, `model` (whose tokenizer measures savings), `level`
(`conservative` / `balanced` / `aggressive`), `use_llm` (default `false`; sends the
text to Anthropic).

`OptimizeOut` returns one or two `candidates` (`rules`, and `llm` when Claude ran),
the index of the recommended one in `selected`, and a `selection_reason`. Each
candidate lists its `edits` against the original (UTF-16 offsets), each with
`tokens_saved` (measured on the surrounding sentence with the request's tokenizer, or
`null` when the tokenizer cannot run locally), `issues`, and `default_accepted`.
`token_count` and `original_tokens` are full-text counts by the same tokenizer and carry
its `count_kind`. `skipped_no_savings` and `skipped_failed_check` say how many rule
matches were dropped and why.

`llm.status` is one of `used`, `not_requested`, `not_configured`, `too_long`,
`rate_limited`, `failed` (with an `error` code: `llm_refused`, `llm_truncated`,
`llm_bad_output`, `provider_auth_failed`, `provider_forbidden`, `model_not_found`,
`provider_rate_limited`, `provider_error`, `provider_unreachable`). A failed Claude call
never fails the request: the rule-based candidate is still returned.

Limits: texts up to `COMPRESSO_ANALYZE_MAX_CHARS` (413 above it);
`COMPRESSO_OPTIMIZE_RATE_LIMIT_PER_MINUTE` optimize/verify calls per user;
Claude calls up to `COMPRESSO_OPTIMIZER_LLM_MAX_CHARS` characters and
`COMPRESSO_LLM_RATE_LIMIT_PER_MINUTE` per user.

Phase 3 adds comparison, pricing and history:

| Endpoint | Auth | Purpose |
|---|---|---|
| `GET /api/v1/pricing` | public | Official list prices per model (USD per 1M input/output tokens, long-prompt tiers, source URL, date read). `price` is null, with `no_price_reason`, where the provider publishes no price. |
| `POST /api/v1/compare` | signed in | Counts `original` and optional `optimized` with each requested model's own tokenizer, with the input cost of sending each once at the listed price. Provider-counted models without credentials are `unavailable`, never estimated. |
| `POST /api/v1/history` | signed in | Save a result. The server recounts both texts with the model's tokenizer and re-runs the checks; client-supplied counts are not accepted. |
| `GET /api/v1/history?limit=&offset=` | signed in | Saved results in the personal workspace, newest first, without the full texts. |
| `GET /api/v1/history/summary` | signed in | Saved-result count, average reduction (percent), input cost saved at list prices, and token totals per model. |
| `GET /api/v1/history/{id}` | signed in | One saved result with both texts. Another workspace's id returns 404. |
| `DELETE /api/v1/history/{id}` / `DELETE /api/v1/history` | signed in | Delete one saved result, or all of them. |

Phase 4 adds documents, projects, privacy controls and provider sign-in:

| Endpoint | Auth | Purpose |
|---|---|---|
| `POST /api/v1/documents/extract` | signed in | Multipart `file` (.txt, .md, .docx, .pdf; up to `COMPRESSO_DOCUMENT_MAX_BYTES`). Returns the plain text, format, character count, page count (PDF) and warnings. The file is read in memory and not stored. 422 with a specific `code` (`unsupported_format`, `format_mismatch`, `not_utf8`, `encrypted`, `no_text`, `document_too_complex`, …) when it can't be read. |
| `GET /api/v1/projects` | signed in | Projects in the personal workspace, by name, each with its number of saved results. |
| `POST /api/v1/projects` | signed in | Create a project (`name`, optional `description`). Names are unique per workspace (409 `project_exists`). |
| `GET` / `PATCH` / `DELETE /api/v1/projects/{id}` | signed in | Read, rename/describe, or delete a project. Deleting keeps its saved results, ungrouped. |
| `GET /api/v1/history?project_id=` | signed in | Saved results in one project. |
| `PUT /api/v1/history/{id}/project` | signed in | Move a saved result into a project (`project_id`), or out of one (`null`). `POST /api/v1/history` also accepts `project_id`. |
| `GET` / `PUT /api/v1/account/privacy` | signed in | Retention setting (`history_retention_days`, 1–3650 or null to keep), what is stored, and whether the account has a password. Saving a shorter period deletes older results immediately. |
| `GET /api/v1/account/export` | signed in | One JSON file (`compresso-export/1`) with the account, sign-in methods, session times, workspace, projects and every saved result with both texts. Password and session hashes are not included. |
| `POST /api/v1/account/delete` | signed in | Permanently delete the account and everything it owns. Body: `confirm_email` (must match) and `password` (required when the account has one). |
| `GET /api/v1/auth/oauth/providers` | public | Google and GitHub, each with `configured` (server has a client id and secret). |
| `GET /api/v1/auth/oauth/{provider}/start?next=` | public | Redirect to the provider (authorization code + PKCE S256). 404 `oauth_not_configured` without credentials. |
| `GET /api/v1/auth/oauth/{provider}/callback` | public | Provider redirect target. Signs in, creates an account, or (when signed in) links the identity, then redirects to `next`; on failure redirects to `/login` or `/workspace/settings` with `oauth_error=<code>`. |
| `GET /api/v1/auth/oauth/linked` | signed in | Linked providers and whether a password is set. |
| `DELETE /api/v1/auth/oauth/{provider}` | signed in | Unlink a provider; 409 `last_sign_in_method` if it is the only way to sign in. |
| `GET /api/v1/credentials` | signed in (session only) | Whether this server can store provider keys (`enabled`) and, per provider (`anthropic`), `status` (`active`, `unreadable`, `none`), the last four characters (`hint`), dates and what the key is used for. The key itself is never returned. |
| `PUT /api/v1/credentials/{provider}` | signed in (session only) | Body `api_key`. The key is checked once with the provider (`GET /v1/models`), then stored encrypted, replacing any earlier key. 422 `invalid_provider_key` (wrong format or rejected by the provider), 502 `provider_unreachable`, 503 `credentials_not_configured` when the server has no `COMPRESSO_CREDENTIALS_SECRET`. |
| `DELETE /api/v1/credentials/{provider}` | signed in (session only) | Delete the stored key (204); 404 `credential_not_found`. |

Phase 8 (private beta, [details](../architecture/private-beta.md)):

| Endpoint | Auth | Purpose |
|---|---|---|
| `GET /api/v1/auth/signup-mode` | public | `{"mode": "open" \| "invite"}`. With `invite`, `POST /auth/signup` needs `invite_code` (403 `invite_required`, 422 `invite_invalid`), and `GET /auth/oauth/{provider}/start` takes `invite=` for new accounts. |
| `POST /api/v1/feedback` | signed in | `kind` (`bug`, `idea`, `general`, `result`), `message`, `page`. For `result`: `meaning` (`kept`/`changed`), `rule_ids`, `mode`, `level`, `model_id`, and `original_text` / `optimized_text` only if the user chose to attach them. 50 per user per day (429). |
| `GET /api/v1/feedback` | signed in | Your feedback, newest first, with its status. |
| `GET` / `PUT /api/v1/onboarding` | signed in | Getting-started steps (`analyze`, `optimize`, `save`, `compare`, `project`, optional `api_key`, `provider_key`), each `done` from what the account has done; `PUT {"dismissed": bool}` hides or shows the checklist. |
| `GET` / `POST /api/v1/admin/invites` | administrator | List invitations (status, uses, accounts created), or create one (`email`, `note`, `max_uses` 1–1000, `expires_in_days` 1–365 or null). The code and link are returned once. |
| `DELETE /api/v1/admin/invites/{id}` | administrator | Withdraw an invitation. Accounts already created are kept. |
| `GET /api/v1/admin/feedback?status=&kind=&limit=&offset=` | administrator | Feedback with the sender's email and any attached texts. |
| `PATCH /api/v1/admin/feedback/{id}` | administrator | `status`: `new`, `reviewed` or `closed`. Audited. |
| `GET /api/v1/admin/metrics/savings?days=` | administrator | Savings measured on optimization requests (counts only) for 1–365 days: exact runs only, per-run median/p25/p75, by level, mode and tokenizer; token totals only within one tokenizer. |
| `GET /api/v1/admin/metrics/accuracy?days=` | administrator | Users' meaning ratings and flagged rules, and the meaning check's score on the labelled set. |

With a workspace Anthropic key, `/analyze`, `/models`, `/pricing/compare`, `/optimize/*`
and `/optimize/capabilities` use it for Claude token counts and the Claude rewrite instead of
the server's key, and `llm.key` in `/optimize/capabilities` says which is in use
(`workspace`, `server` or `none`). Claude calls made with the workspace's own key don't
count against the plan's `claude` meter. Developer API keys can't read or change provider
keys, but requests made with them use the workspace's key the same way.

Phase 5 adds API keys and usage. Calling with a key is described in
[public-api.md](public-api.md).

| Endpoint | Auth | Purpose |
|---|---|---|
| `GET /api/v1/developer/keys` | signed in (session only) | Keys in the personal workspace: name, prefix, status (`active`/`expired`/`revoked`), created, last used, expiry. Never the secret. |
| `POST /api/v1/developer/keys` | signed in (session only) | Create a key (`name`, optional `expires_in_days`). The response's `secret` is the only time the full key is returned. 409 `too_many_keys` above `COMPRESSO_API_KEYS_PER_WORKSPACE` active keys. |
| `POST /api/v1/developer/keys/{id}/revoke` | signed in (session only) | Revoke immediately. |
| `GET /api/v1/developer/usage?days=` | signed in (session only) | Requests made with the workspace's keys over 1–90 UTC days: totals, errors, rate-limited, per day, per endpoint (with average duration) and per key. |

Phase 6 adds plans, metering and administration:

| Endpoint | Auth | Purpose |
|---|---|---|
| `GET /api/v1/plan` | signed in | The workspace's plan, this UTC month's usage per metered feature against its limits, the reset time, listed plans, and `billing_configured` (false: there is no payment integration). |
| `GET /api/v1/admin/overview` | administrator (session) | Users (total, active, suspended, admins, new in 30 days), workspaces per plan, saved results, active API keys, this month's metered uses across workspaces, and assignable plans. |
| `GET /api/v1/admin/users?query=&limit=&offset=` | administrator (session) | Accounts with plan, status, saved-result count and this month's uses. Metadata only, never saved texts. |
| `PATCH /api/v1/admin/users/{id}` | administrator (session) | `status` (`active`/`suspended`; suspending revokes sessions and stops API keys) and/or `plan`. Admins can't change their own status (409). Every change is audited. |
| `GET /api/v1/admin/audit` | administrator (session) | Administrative changes, newest first. |

Metered endpoints return 429 `quota_exceeded` (with `details.metric`, `details.limit`,
`details.resets_at`) once a workspace reaches its plan's monthly limit for that feature;
the per-minute 429 `rate_limited` is separate. `UserOut` now has `is_admin` and
`WorkspaceOut` has `plan`.

Phase 9 (public launch):

| Endpoint | Auth | Purpose |
|---|---|---|
| `GET /api/v1/plans` | public | The listed plans with their monthly limits, the metered features with labels, `billing_configured` (false: nothing is for sale) and `signup_mode`. Used by the Pricing page. |
| `GET /api/v1/support` | public | `{"email": ...}`: the support address (`COMPRESSO_SUPPORT_EMAIL`), or null. |
| `POST /api/v1/client-errors` | public | A browser error report: `kind` (`render`, `error`, `rejection`), `message` (only its first line is kept), `page` (path; query and fragment are dropped), optional `digest` and `release`. 204. Rate limited per IP (`COMPRESSO_CLIENT_ERROR_RATE_LIMIT_PER_MINUTE`, 429). Linked to the account when signed in. |
| `GET /api/v1/admin/errors?days=` | administrator | Error groups over 1–90 days: source (`api`/`web`), kind, where it happened, route, count, accounts affected, first and last time, last request id and release. Server errors are recorded by the API itself, without the exception's message. |
| `GET /api/v1/admin/health` | administrator | Checks (`database`, `redis`, `anthropic`, `error_tracking`: `ok`, `unavailable` or `not_configured`) and request counts, 4xx/5xx and p50/p95 latency per route over the last 15 minutes, for the API process that answered (`scope: "this_process"`). |

Every error response's codes are listed in [troubleshooting](../guides/troubleshooting.md).
