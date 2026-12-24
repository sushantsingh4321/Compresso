# Sign-in and accounts

## Ways to sign in

- **Email and password.** Passwords need at least 12 characters and are stored as Argon2
  hashes.
- **Google or GitHub**, when the server has them configured. A new provider sign-in
  creates an account from the provider's verified email. If an account with that email
  already exists, sign in with its password first and link the provider in Settings.

Several failed attempts in a few minutes pause sign-in for that address and network
(`rate_limited`).

## Sessions

Signing in sets one `HttpOnly` cookie; the server stores only a hash of it. A session lasts
14 days by default (`COMPRESSO_SESSION_TTL_HOURS`). Signing out ends it; suspending an
account or deleting it ends all of its sessions.

## Invitation-only servers

With `COMPRESSO_SIGNUP_MODE=invite`, creating an account (with a password or a provider)
needs an invitation link from an administrator. Existing accounts sign in as usual.

## Linking and unlinking providers

Settings → Sign-in methods lists the linked providers. You can unlink one as long as you
keep another way to sign in (`last_sign_in_method`).

## Setting up Google and GitHub (operators)

Each provider is offered only when both its client id and secret are set. The callback URL
to register is

```
<COMPRESSO_PUBLIC_WEB_URL>/api/v1/auth/oauth/<google|github>/callback
```

for example `http://localhost:3000/api/v1/auth/oauth/google/callback` in development.

**Google**

1. In Google Cloud Console → APIs & Services → OAuth consent screen, set up an external
   app with the scopes `openid`, `email` and `profile`. Add test users while it is in
   testing.
2. Credentials → Create credentials → OAuth client ID → Web application. Add the callback
   URL above under *Authorized redirect URIs*.
3. Set `COMPRESSO_OAUTH_GOOGLE_CLIENT_ID` and `COMPRESSO_OAUTH_GOOGLE_CLIENT_SECRET`.

**GitHub**

1. GitHub → Settings → Developer settings → OAuth Apps → New OAuth App.
2. Homepage URL: `COMPRESSO_PUBLIC_WEB_URL`. Authorization callback URL: the callback URL
   above with `github`.
3. Generate a client secret, and set `COMPRESSO_OAUTH_GITHUB_CLIENT_ID` and
   `COMPRESSO_OAUTH_GITHUB_CLIENT_SECRET`.

In development put these in `apps/api/.env` (git-ignored) and restart the API. On AWS they
are Secrets Manager values ([deployment](../deployment/README.md#optional-integrations)).
Restart, then check `GET /api/v1/auth/oauth/providers`: each should say `"configured": true`.

How the flow is protected (PKCE, signed state, account resolution) is described in
[workspace data → provider sign-in](../architecture/workspace-data.md#provider-sign-in-oauth).

## API keys

Code uses API keys, not sessions: see the [API tutorial](api-tutorial.md). Keys can't sign in
to the web app or manage keys.
