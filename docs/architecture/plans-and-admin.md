# Plans, metering and administration (Phase 6)

## Plans are limits, not prices

`app/modules/plans/plans.py` defines the plans and their monthly limits per metered feature
(`None` = no limit): **Free**, **Pro**, and **Unlimited** (unlisted; assignable by an
administrator). These limits are this server's configuration. **Billing is not implemented**:
there are no prices, no checkout and no upgrade button, and `GET /plan` reports
`billing_configured: false`. An administrator changes a workspace's plan (ADR-013).

## Metering

| Metric | Counted when |
|---|---|
| `analyze` | `POST /analyze` passes the size and rate-limit checks |
| `optimize` | `POST /optimize/text` or `/optimize/prompt` passes them |
| `verify` | `POST /verify` passes them |
| `compare` | `POST /compare` passes them |
| `claude` | an optimize/verify request asks for Claude (`use_llm`) and Claude is configured |
| `document` | an upload is read successfully (`POST /documents/extract`) |
| `api_request` | any request authenticated with an API key passes the per-key rate limit |

A request with an API key counts both `api_request` and its feature. Counts are per
workspace per UTC calendar month (`usage_counters`, unique `workspace + period + metric`).
The increment is one conditional `UPDATE … SET count = count + 1 WHERE count + 1 <= limit`,
so concurrent requests can't exceed a limit; the first use of a month inserts the row and
retries on a unique-key race. A request that is counted but then fails validation inside
the feature (for example an unknown model) still counts: metering happens before the work.

Metering counts requests, not tokens. Token counts belong to a tokenizer and are never
summed across models (ADR-007), so no "tokens used" total is shown.

## Administration

- `users.is_admin` is set only from the server: `python -m scripts.set_admin EMAIL`
  (`--revoke` to remove), using `COMPRESSO_DATABASE_URL`. There is no way to become an
  admin through the API.
- Admin routes need a browser session of an admin; API keys never reach them (401), and
  other users get 403 `not_admin`.
- Admins see account metadata and counts (email, status, plan, number of saved results,
  this month's uses). They cannot read saved texts, projects or exports.
- Suspending an account revokes all its sessions; API keys stop working because key
  authentication checks the owner's status. Admins can't change their own status.
- `audit_events` records every change (plan, status, admin grants from the CLI) with ids
  and old/new values, not personal content. If the acting admin deletes their account, the
  event stays with no actor.
