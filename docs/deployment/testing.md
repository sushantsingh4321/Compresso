# Security and load testing

## Security testing (automated, in CI)

| Check | Where | What it proves |
|---|---|---|
| Route walk | `apps/api/tests/test_security.py` | Every operation in the OpenAPI document, including ones added later, answers 401 without credentials unless it's on an explicit public list. Every state-changing route refuses a request with a session cookie from a foreign `Origin` (403 `origin_rejected`). An API key reaches only the five public-API routes and gets 401 everywhere else. Malformed session cookies are rejected. |
| Isolation tests | `test_history.py`, `test_projects.py`, `test_developer.py`, … | Another workspace's ids return 404, never data. |
| Auth tests | `test_auth.py`, `test_oauth.py` | Login rate limits, session revocation, OAuth state forgery/expiry, no account takeover by email. |
| Static analysis | `ruff` with the `S` (bandit) rules, `mypy --strict`-style settings | Common Python security mistakes (hard-coded secrets, unsafe calls). |
| Dependencies | CI job `audit`: `pip-audit` on the locked API dependencies, `npm audit --omit=dev --audit-level=high` | No known vulnerable runtime dependencies. On 2026-12-23 both reported none. |
| Configuration | `test_config.py` | Staging/production refuse development secrets, insecure cookies and non-HTTPS URLs. |
| Headers | `test_ops.py`, `next.config.ts` | API: `nosniff`, `default-src 'none'` CSP, `frame-ancestors 'none'`, HSTS when enabled. Web: CSP, frame denial, HSTS when enabled. |

Not done yet: an external penetration test and a dynamic scan (for example OWASP ZAP)
against a deployed staging environment. Run both before the public launch.

## Load testing

`apps/api/scripts/loadtest.py` is a closed-loop load generator: N virtual users each send
a request, wait for the answer and repeat. It reports throughput, status codes and latency
percentiles.

```bash
cd apps/api
COMPRESSO_API_KEY=cmp_... uv run python -m scripts.loadtest \
  --base-url https://staging.example.com --endpoint optimize --concurrency 20 --duration 60
```

Use an account on the Unlimited plan (monthly quotas otherwise answer 429) and raise
`COMPRESSO_API_KEY_RATE_LIMIT_PER_MINUTE` and the per-endpoint limits on the target, unless
the limits are what you're testing.

### Local baseline (2026-12-23)

One uvicorn process on an Apple M2 laptop, Python 3.12, SQLite. 10 virtual users for 20
seconds each, API key auth, `gpt-4o` tokenizer, a 330-character text.

| Endpoint | Requests/s | Errors | p50 ms | p95 ms | p99 ms |
|---|---|---|---|---|---|
| `POST /api/v1/analyze` (with insights) | 208.7 | 0 of 4,198 | 14.4 | 167.9 | 791.2 |
| `POST /api/v1/optimize/text` (rules, balanced) | 62.4 | 0 of 1,251 | 157.6 | 185.8 | 205.4 |
| `POST /api/v1/compare` (3 models) | 201.9 | 0 of 4,084 | 14.6 | 161.1 | 790.0 |

This is a development baseline, **not a production capacity figure**:
- Every request writes a usage row and a metering update. SQLite serialises writes, which
  probably causes the long tails on the fast endpoints; PostgreSQL doesn't serialise them
  the same way.
- Optimization is CPU-bound (rule matching and per-edit token measurement), about 16 ms of
  CPU per request on this machine. It scales with tasks, not with concurrency inside one
  task.

Repeat the run against staging (Fargate, RDS, Valkey) before choosing `api_min_count` and
`api_cpu` for production, and record the results here.
