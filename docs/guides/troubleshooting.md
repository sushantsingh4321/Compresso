# Troubleshooting

Every API error has the same shape:

```json
{"error": {"code": "rate_limited", "message": "…", "details": null, "request_id": "5635a1c2…"}}
```

The web app shows the message, and for server errors a **reference** (the start of the
`request_id`). Quote it when you ask for help: it identifies the request in the server's
logs. The `X-Request-ID` response header carries the same value.

A test (`apps/api/tests/test_docs.py`) fails if the API can return a code that this page
doesn't list.

## General

| Code | Status | Meaning | What to do |
|---|---|---|---|
| `bad_request` | 400 | The request is malformed. | Check the body against `/api/docs`. |
| `validation_error` | 422 | A field is missing or invalid; `details` lists each with its location. | Fix the listed fields. Submitted values are never echoed back. |
| `not_found` | 404 | No such resource, or it belongs to another workspace. | Check the id. |
| `method_not_allowed` | 405 | Wrong HTTP method for this path. | See `/api/docs`. |
| `conflict` | 409 | The change conflicts with the current state. | Reload and try again. |
| `payload_too_large` | 413 | The text is over the length limit (100,000 characters by default; `details.max_chars`). | Split the text. |
| `rate_limited` | 429 | Too many requests in a short time. | Wait a minute. Sign-in limits last a few minutes. |
| `quota_exceeded` | 429 | The workspace reached its plan's monthly limit for a feature (`details.metric`, `details.limit`, `details.resets_at`). | Wait for the reset (start of the UTC month), or ask for a higher limit through Support. |
| `http_error` | other | An HTTP error without a more specific code. | Retry; report it with the reference if it repeats. |
| `internal_error` | 500 | Something failed on the server. It has been recorded for the administrators. | Retry. If it repeats, send the reference through Support. |
| `origin_rejected` | 403 | A browser request came from a site this server doesn't trust (CSRF protection). | Use the app from its own address. Operators: check `COMPRESSO_ALLOWED_ORIGINS`. |

In the web app, `service_unavailable` means the API could not be reached at all (the
message comes from the browser, not the server), and `unexpected_response` that it answered
with something that wasn't an API response. Both are usually a deployment problem.

## Signing in and accounts

| Code | Status | Meaning | What to do |
|---|---|---|---|
| `not_authenticated` | 401 | You are not signed in. | Sign in. |
| `session_expired` | 401 | Your session ended (expiry, sign-out elsewhere, suspension). | Sign in again. |
| `invalid_credentials` | 401 | Wrong email or password (the same message either way). | Check both, or sign in with Google/GitHub if that's how you signed up. |
| `account_inactive` | 401 | The account is suspended. | Contact the server's administrators. |
| `email_taken` | 409 | An account with this email exists. | Sign in instead. |
| `invite_required` | 403 | This server is invitation-only. | Use the invitation link you were sent. |
| `invite_invalid` | 422 | The invitation is expired, used up, withdrawn, or for a different email. | Ask for a new one. |
| `forbidden` | 403 | You can't do this. | — |
| `not_admin` | 403 | Administrators only. | — |
| `confirmation_mismatch` | 422 | Account deletion: the email typed doesn't match. | Type the account's email exactly. |
| `last_sign_in_method` | 409 | Unlinking this provider would leave no way to sign in. | Set a password or link another provider first. |
| `oauth_not_configured` | 404 | This server has no credentials for that provider. | Operators: see [sign-in](authentication.md#setting-up-google-and-github-operators). |

### Google and GitHub sign-in

A failed provider sign-in returns to the sign-in page (or Settings, when linking) with
`?oauth_error=<code>`:

| Code | Meaning |
|---|---|
| `not_configured` | The provider isn't configured on this server. |
| `state_mismatch` | The sign-in link expired or was opened in another browser. Start again. |
| `state_expired` | The sign-in took more than 10 minutes. Start again. |
| `denied` | You cancelled at the provider. |
| `provider_error` | The provider returned an error. Operators: check the callback URL registered with the provider. |
| `provider_unreachable` | The provider couldn't be reached. |
| `exchange_failed` | The provider didn't accept the sign-in code. Operators: check the client secret. |
| `no_verified_email` | The provider account has no verified email. Verify one there. |
| `account_exists` | An account with this email exists. Sign in with its password, then link the provider in Settings. |
| `identity_in_use` | That provider account is linked to a different Compresso account. |
| `account_inactive` | The account is suspended. |
| `invite_required`, `invite_invalid` | As above. |

## API keys

| Code | Status | Meaning |
|---|---|---|
| `invalid_api_key` | 401 | Not a Compresso key, unknown, or its account is suspended. Send `Authorization: Bearer cmp_…`. |
| `api_key_revoked` | 401 | The key was revoked. Create a new one. |
| `api_key_expired` | 401 | The key passed its expiry date. Create a new one. |
| `too_many_keys` | 409 | The workspace has the maximum number of active keys (25 by default). Revoke one. |

## Projects and plans

| Code | Status | Meaning |
|---|---|---|
| `project_exists` | 409 | A project with this name exists. |
| `too_many_projects` | 409 | The workspace has the maximum number of projects. |
| `unknown_plan` | 422 | Administration: no such plan. |
| `cannot_change_self` | 409 | Administration: you can't change your own status. |
| `invite_not_found` | 404 | Administration: no such invitation. |
| `feedback_not_found` | 404 | Administration: no such feedback. |

## Models and token counts

| Code | Status | Meaning |
|---|---|---|
| `unknown_model` | 422 | No model with that id. See `GET /api/v1/models`. |

When one model's count fails, the others are still returned; that model's result has
`status: "unavailable"` or `"error"` and one of these codes:

| Code | Meaning |
|---|---|
| `provider_not_configured` | A Claude model, without an Anthropic key on the server or in your workspace. |
| `tokenizer_not_installed` | A Llama model whose tokenizer the operator hasn't installed (it needs Meta's licence). |
| `tokenizer_access_denied` | The tokenizer download was refused (licence not accepted for the token used). |
| `tokenizer_download_failed` | The tokenizer couldn't be downloaded. |
| `tokenizer_integrity_failed` | A downloaded tokenizer didn't match its pinned checksum and wasn't used. |
| `tokenizer_error` | The tokenizer failed on this text. |
| `provider_auth_failed` | The Anthropic key was rejected. |
| `model_not_found` | Anthropic doesn't offer that model to this key. |
| `provider_rate_limited` | Anthropic rate-limited the request. |
| `provider_error` | Anthropic returned an error. |
| `provider_unreachable` | Anthropic couldn't be reached. |

## Claude rewrite and review

A failed Claude call never fails an optimization: the rule-based result is still returned,
and `llm.status` says what happened (`not_configured`, `too_long`, `rate_limited`, or
`failed` with `llm.error`):

| Code | Meaning |
|---|---|
| `llm_refused` | Claude declined to process the text. |
| `llm_truncated` | Claude's answer was cut off. Try a shorter text. |
| `llm_bad_output` | Claude's answer couldn't be read. Retry. |
| `provider_auth_failed`, `provider_forbidden` | The Anthropic key was rejected, or can't use the model. |
| `model_not_found`, `provider_rate_limited`, `provider_error`, `provider_unreachable` | As above. |

## Your Anthropic key

| Code | Status | Meaning |
|---|---|---|
| `credentials_not_configured` | 503 | This server can't store provider keys (no `COMPRESSO_CREDENTIALS_SECRET`). |
| `invalid_provider_key` | 422 | Not an Anthropic key, or Anthropic rejected it. |
| `provider_unreachable` | 502 | Anthropic couldn't be reached to check the key. Try again. |
| `credential_not_found` | 404 | There is no stored key to delete. |

## Documents

An upload that can't be read returns 422 with one of these codes (`document_rejected` if none applies):

| Code | Meaning |
|---|---|
| `unsupported_format` | Not .txt, .md, .docx or .pdf (.doc, .odt and .pages are not supported). |
| `format_mismatch` | The file's name and contents don't match. |
| `empty` | The file is empty. |
| `not_text` | A .txt or .md file that isn't text. |
| `not_utf8` | The text isn't UTF-8. Save it as UTF-8. |
| `encrypted` | The PDF is password-protected. |
| `too_many_pages` | The PDF has more pages than allowed. |
| `no_text` | No text found (for example a scanned PDF; there is no OCR). |
| `unreadable` | The file is damaged or couldn't be parsed. |
| `document_too_complex` | The document expands to more data than accepted. |

Files over the size limit (5 MB by default) return 413 `payload_too_large`.

## Something else

- **Counts differ from the provider's bill.** Providers add tokens for message framing,
  system prompts and tools. Compresso counts the text you give it; Claude counts include
  Anthropic's per-message framing.
- **An edit I expected wasn't suggested.** Edits that save no tokens with the chosen
  tokenizer, or that fail their checks, are dropped; the result says how many.
- **Nothing was saved when I closed the tab.** Results are stored only when you press Save.

Still stuck? See [Support](../operations/support.md).
