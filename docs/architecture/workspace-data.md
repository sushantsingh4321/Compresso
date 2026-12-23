# Documents, projects, privacy and provider sign-in (Phase 4)

## Documents

`app/modules/documents/extract.py` turns an upload into plain text for the editor.

- The format is decided by content, not the file name: `%PDF-` is a PDF, a ZIP containing
  `word/document.xml` is a Word document, anything else must be UTF-8 (or BOM-marked UTF-16)
  text. A name that disagrees with the content is rejected (`format_mismatch`); legacy `.doc`,
  `.odt`, executables and binary data are refused rather than guessed at.
- Word: paragraphs and table rows (cells joined with ` | `) in document order. Images and
  embedded objects are skipped, with a warning. A ZIP bomb guard limits the total
  uncompressed size (50 MB) and the compression ratio (200×).
- PDF (pypdf): text layer only. Encrypted files and files over 500 pages are refused; pages
  with no text (usually scans) are listed in a warning, and a PDF with no text at all fails
  with `no_text`. There is **no OCR**. Layout (columns, tables) is not reconstructed, and the
  UI says so.
- Whitespace is normalised (line endings, trailing spaces, runs of blank lines).
- Nothing is stored: the bytes are read in memory, the text is returned, and the request ends.
  The text then follows the same path as typed text.

## Projects

`projects` rows belong to a workspace (`ON DELETE CASCADE`); names are unique per workspace.
`optimization_runs.project_id` is nullable with `ON DELETE SET NULL`, and the service also
clears it explicitly, so deleting a project never deletes saved results. Every lookup is
scoped to the caller's workspace and another workspace's ids return 404.

## Privacy controls

- **Retention.** `workspaces.history_retention_days` (null keeps results until deleted).
  Saved results older than the period are deleted when the setting is saved and whenever
  history, a saved result, the privacy settings or the export are read. There is no
  background worker yet, so an expired row can sit in the database until the next of those
  requests; it is never shown or exported after expiry.
- **Export.** `GET /account/export` returns one JSON document with everything stored about
  the user. Secrets (password hash, session token hashes) are left out.
- **Account deletion.** Requires the account's email and, for password accounts, the
  password. Rows are deleted explicitly, children first (results, projects, workspace,
  sessions, linked identities, user), so the outcome does not depend on the database
  enforcing foreign-key cascades. The session cookie is cleared.

## Provider sign-in (OAuth)

Authorization code flow with PKCE (S256) for Google (OpenID Connect userinfo) and GitHub
(`/user` plus the primary verified address from `/user/emails`).

- A provider is offered only when both `COMPRESSO_OAUTH_<PROVIDER>_CLIENT_ID` and
  `_CLIENT_SECRET` are set; otherwise the sign-in page and Settings show it as
  "not configured", and `/start` returns 404.
- State, PKCE verifier and return path are kept in a 10-minute `HttpOnly`, `SameSite=Lax`
  cookie scoped to `/api/v1/auth/oauth`, signed with HMAC-SHA256 using the session secret.
  The callback rejects a missing, forged, expired or other-provider state before contacting
  the provider.
- The redirect URI is `COMPRESSO_PUBLIC_WEB_URL/api/v1/auth/oauth/<provider>/callback`; it
  goes through the web app's `/api` rewrite so the session cookie is first-party. Register
  exactly this URL with the provider.
- `next` accepts only same-site paths (no scheme, no `//` or `/\`).
- Account resolution (ADR-010):
  1. An identity already linked signs in its user.
  2. A signed-in user who starts the flow links the identity to their own account.
  3. If an account already uses the provider's email, it is **not** linked automatically;
     the person must sign in with their password and link from Settings. This prevents a
     provider account from taking over a password account.
  4. Otherwise a new account is created from a verified email (`email_verified = true`,
     no password).
- Unlinking is refused when it would leave the account with no way to sign in.
- Tests use `httpx.MockTransport`; the real provider endpoints have not been exercised from
  this environment because no client credentials are configured here.
