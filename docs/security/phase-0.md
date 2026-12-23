# Security notes — Phase 0

## Implemented
- Argon2id password hashing (argon2-cffi defaults), transparent rehash on login when parameters change.
- Login timing equalised for unknown emails; identical error message for unknown email and wrong password.
- Server-side sessions; only HMAC of the token stored; revocation on logout; suspended users lose access immediately.
- Cookies: `HttpOnly`, `SameSite=Lax`, `Secure` enforced outside development (startup fails otherwise).
- CSRF: Origin/Referer allow-list for cookie-authenticated writes.
- No CORS policy: the API is same-origin behind the Next.js rewrite.
- Validation errors never echo submitted values (passwords).
- Structured logs exclude bodies, cookies and auth headers; every response carries `X-Request-ID`.
- Security headers on the web app: `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy`, `Permissions-Policy`.
- Post-login redirect (`?next=`) restricted to same-site relative paths.
- Rate limiting on signup (per IP) and login (per IP and per account).
- Staging/production refuse to start with the development session secret.

## API keys (Phase 5)
- Keys carry 256 bits of randomness; only an HMAC-SHA256 keyed with the server secret is stored, plus a 10-character display prefix.
- Keys authenticate only the analysis/optimization/verification/comparison endpoints; account management requires a session.
- Bearer requests carry no cookie, so the Origin check does not apply to them; CORS is not enabled.
- Revocation and expiry take effect on the next request.

## Deployment (Phase 7)
- TLS 1.2+/1.3 at the ALB, HTTP redirected; HSTS from both web and API.
- Database and cache in private subnets, encrypted at rest with a customer KMS key and in transit (`rds.force_ssl`, Valkey TLS).
- Secrets in Secrets Manager; generated secrets never enter Terraform state.
- Tasks run as non-root with no AWS permissions; GitHub deploys use OIDC with a role limited to one environment.
- Security and load testing: `docs/deployment/testing.md`.

## Known limitations (tracked)
| Limitation | Planned fix |
| --- | --- |
| Rate limiters fail open if Redis is unreachable (logged), so a cache outage removes per-minute limits; monthly quotas in PostgreSQL still apply. Without `COMPRESSO_REDIS_URL` limits are per process. | Alarm on the `rate_limit_redis_unavailable` log event. |
| In local development the Next.js rewrite passes a client-set `X-Forwarded-For` through. On AWS the ALB sends `/api/*` straight to the API and only the VPC CIDR is trusted (`FORWARDED_ALLOW_IPS`), so the client IP comes from the ALB. | Resolved for the AWS deployment (Phase 7). |
| Email verification and password reset not implemented (no outgoing email). Duplicate-email signup returns 409 (reveals that an account exists). OAuth sign-in is implemented (Phase 4) but untested against the real providers. | With an email-sending service, a verification flow replacing the 409. |
| The web CSP allows `'unsafe-inline'` scripts because Next.js inlines hydration data; other directives are strict. | Nonce-based CSP (needs dynamic rendering of every page). |
| — | Expired sessions, retention-expired results and old API usage are purged daily by `scripts.maintenance` (Phase 7). |
