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

## Known limitations (tracked)
| Limitation | Planned fix |
| --- | --- |
| Rate limiters (including per-API-key limits) are in-memory: correct for one API process only. | Shared (Redis) backend before running >1 replica (Phase 7). |
| Per-IP limits trust `X-Forwarded-For`, which the Next.js rewrite passes through if the client sets it, so per-IP signup limits can be bypassed. Per-account login limits cannot. | Configure the trusted proxy chain (CloudFront → ALB → web → API) and derive the client IP from the rightmost trusted hop (Phase 7). |
| Email verification and password reset not implemented (no outgoing email). Duplicate-email signup returns 409 (reveals that an account exists). OAuth sign-in is implemented (Phase 4) but untested against the real providers. | With an email-sending service, a verification flow replacing the 409. |
| No Content-Security-Policy yet. | Add nonce-based CSP once third-party scripts are known (Phase 7). |
| Expired session rows are not purged; retention deletes saved results on read, not on a schedule. | Scheduled cleanup jobs once background workers exist. |
