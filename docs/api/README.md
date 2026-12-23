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
