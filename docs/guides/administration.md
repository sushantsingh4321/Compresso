# Administration

Administrators see **Administration** in the workspace navigation. Grant the role from
`apps/api`, with the same database settings as the API:

```bash
uv run python -m scripts.set_admin you@example.com          # grant
uv run python -m scripts.set_admin you@example.com --revoke # remove
```

On AWS, run it as a one-off task ([deployment](../deployment/README.md)). Every change an
administrator makes is written to the audit log.

## What administrators can and can't see

They can see account metadata (email, plan, status, counts of use), feedback and any texts
a user chose to attach to it, error records, and counts recorded for each optimization.
**They can't see saved results or API request content**, and nothing in the admin views
shows a user's texts unless that user attached them to feedback.

## Accounts

- **Overview**: users (active, suspended, admins, new this month), workspaces per plan,
  saved results, active API keys and this month's metered use.
- **Users**: search by email; change a workspace's plan, or suspend an account.
  Suspending ends its sessions and stops its API keys at once; reactivating restores
  sign-in. You can't change your own status.
- **Audit log**: every administrative change, with who made it and when.

## Plans

Plans are monthly limits per feature, not prices: there is no payment integration.

| Feature | Free | Pro | Unlimited |
|---|---|---|---|
| Token analyses | 3,000 | 50,000 | no limit |
| Optimizations | 500 | 10,000 | no limit |
| Verifications | 500 | 10,000 | no limit |
| Model comparisons | 500 | 10,000 | no limit |
| Claude rewrites and reviews | 25 | 1,000 | no limit |
| Document uploads | 50 | 2,000 | no limit |
| API-key requests | 1,000 | 50,000 | no limit |

New workspaces start on Free. Unlimited is not listed publicly; assign it to staff and
testers. Claude calls made with a workspace's own Anthropic key don't count against the
Claude limit. Limits reset at the start of each UTC month. The definitions are in
`apps/api/app/modules/plans/plans.py`; the public Pricing page reads them from
`GET /api/v1/plans`.

## Beta

- **Invitations**: with `COMPRESSO_SIGNUP_MODE=invite`, create invitation links (optionally
  for one email, with a number of uses and an expiry). The link is shown once. Withdrawing
  one keeps the accounts it created.
- **Feedback**: messages and result ratings, newest first. Mark them reviewed or closed.
- **Measured savings**: savings on real optimization requests, by level, mode and
  tokenizer, from counts only.
- **Meaning accuracy**: users' meaning ratings, the most-flagged rules, and the checker's
  score on the labelled set.

Details: [private beta](../architecture/private-beta.md).

## Operations

- **Health**: whether the database, the shared rate-limit store (Redis), the server's
  Anthropic key and external error tracking are working or configured, and request
  counts, error rates and latency (median, p95) per route for the last 15 minutes. These
  numbers are kept in memory by the API process that answers, so with several replicas
  each shows its own traffic, and a restart clears them. Long-term metrics are in
  CloudWatch on AWS.
- **Errors**: server errors (500s) and errors reported by browsers, grouped by kind and
  place, with how often they happened, when first and last, and how many accounts they
  affected. Records hold the error type, where in the code it happened, the route, the
  release and the request id, never request content or error messages from the server.
  Kept 30 days (`COMPRESSO_ERROR_EVENTS_RETENTION_DAYS`).

To investigate an error, take its request id to the logs: on AWS, CloudWatch Logs Insights
on `/compresso/<env>/api` with `filter request_id = "<id>"`.

## Routine work

- **Maintenance** runs daily on AWS (`scripts/maintenance.py`): it deletes expired sessions,
  saved results past each workspace's retention, and old usage, metric and error records.
  Run it by hand with `uv run python -m scripts.maintenance`.
- **Support requests**: follow the [support runbook](../operations/support.md).
