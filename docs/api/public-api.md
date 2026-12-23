# Public API (API keys)

Create a key on the **Developer API** page. Send it as a bearer token:

```bash
curl https://<your Compresso host>/api/v1/optimize/text \
  -H "Authorization: Bearer $COMPRESSO_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"text": "In order to plan, we met prior to the launch.", "model": "gpt-4o", "level": "balanced", "use_llm": false}'
```

## Endpoints that accept a key

| Endpoint | Purpose |
|---|---|
| `POST /api/v1/analyze` | Token counts and word attribution per model. |
| `POST /api/v1/optimize/text` | Suggested edits for text, each with its token savings and check result. |
| `POST /api/v1/optimize/prompt` | Suggested edits for a prompt; code, examples, schemas and variables are protected. |
| `POST /api/v1/verify` | Critical-information checks for an original/rewrite pair, and counts for both. |
| `POST /api/v1/compare` | Counts and input cost for a text (and its rewrite) across models. |

`GET /api/v1/models`, `GET /api/v1/pricing` and `GET /api/v1/optimize/capabilities` need no
authentication. Request and response schemas are served from the running code at
`/api/docs` (OpenAPI at `/api/openapi.json`, security scheme `ApiKey`).

A key **cannot** manage keys, read usage, history, projects or account data, upload
documents, or change settings: those take a browser session.

## Behaviour

- **Precedence.** If an `Authorization` header is present it must be a valid key; the
  session cookie is then ignored. A malformed header or unknown key returns 401
  `invalid_api_key`; a revoked or expired key returns 401 `api_key_revoked` /
  `api_key_expired`.
- **Limits.** Each key has its own limit (`COMPRESSO_API_KEY_RATE_LIMIT_PER_MINUTE`,
  default 60/min, 429 `rate_limited`). Requests also count against the owning account's
  per-endpoint limits, so several keys don't raise the account's ceiling. Limits are
  in-memory per API process until a shared backend is added at deployment.
- **Claude features.** `use_llm` and Claude models use the server's Anthropic credentials
  and the same per-account Claude limit as the web app; without credentials they report
  `not_configured`.
- **CORS.** Not enabled: keys are for server-side code. Don't put a key in a web page.
- **Errors** use the common shape `{"error": {"code", "message", "details", "request_id"}}`.

## What is recorded

One row per request made with a key: method, route template, status, duration, body size
in bytes, key and time. **No request or response content.** Rows older than
`COMPRESSO_API_USAGE_RETENTION_DAYS` (default 90) are deleted when usage is read. Requests
rejected before the key is read (for example an unknown key) are not recorded against any
workspace.

## Key storage

Keys look like `cmp_` followed by 43 URL-safe characters (256 bits of randomness). The server
stores an HMAC-SHA256 of the key keyed with the server secret, and the first 10 characters
as a display prefix. A lost key cannot be recovered: revoke it and create a new one.
