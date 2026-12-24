# Launch checklist

Steps to take a Compresso server from private beta to public sign-up. Each item says how
to check it.

## Configuration

- [ ] `COMPRESSO_ENVIRONMENT=production`: the API refuses to start with development secrets
      or insecure cookies.
- [ ] `COMPRESSO_SIGNUP_MODE=open`, if sign-up is to be public (`GET /api/v1/auth/signup-mode`).
- [ ] `COMPRESSO_SUPPORT_EMAIL` set to a monitored mailbox (`GET /api/v1/support`).
- [ ] `COMPRESSO_CREDENTIALS_SECRET` set and backed up, so users can add Anthropic keys.
- [ ] `COMPRESSO_ANTHROPIC_API_KEY` set if Claude counts and rewrites should work without a
      user's own key; consider the cost at the plans' Claude limits.
- [ ] Google and GitHub sign-in configured with the production callback URL, and the
      Google consent screen published ([sign-in](../guides/authentication.md)).
- [ ] `COMPRESSO_REDIS_URL` set when running more than one API replica.
- [ ] Llama tokenizers installed, or accepted as "not installed".

## Checks

- [ ] Administration → Operations → Health: every check `ok` or deliberately
      `not_configured`.
- [ ] Sign up, count, optimize, save, compare, export and delete a test account end to end.
- [ ] The CI workflow (`.github/workflows/ci.yml`) is green on the release commit, including the
      security tests and the meaning-accuracy floor.
- [ ] The load test against staging ([testing](../deployment/testing.md)) shows no 5xx.
- [ ] A database backup has been restored once to a scratch instance.

## Content

- [ ] Privacy page matches this deployment (region, retention settings, who operates it).
- [ ] Pricing page shows the plan limits you mean to offer.
- [ ] Docs build in the web app (`/docs`) and links resolve.

## Not built (decide before launch)

- **Payments**: plans can be assigned, not bought. The Pricing page says so.
- **Password reset by email**: no email sending is built.
- **External error tracking** (Sentry or similar): errors are recorded in the database
  and shown to administrators; there is no paging. Use CloudWatch alarms for alerts.
- **Terms of service**: not written. Write them with legal advice before public launch.
