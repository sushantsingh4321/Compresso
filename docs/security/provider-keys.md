# Provider keys (bring your own key)

A workspace can store its own Anthropic API key in **Settings → Provider keys**. With it,
Claude token counts, the Claude rewrite and the meaning review run on the user's own
Anthropic account, and the server doesn't need an Anthropic key of its own.

## What is stored

Table `provider_credentials`: one row per workspace and provider.

| Column | Contents |
|---|---|
| `ciphertext`, `nonce` | The key, encrypted with AES-256-GCM under a random 256-bit *data key* used only for this row. |
| `wrapped_key` | That data key, encrypted with AES-256-GCM under the *master key* (nonce + ciphertext). |
| `key_version` | Which master key wrapped it. |
| `hint` | The key's last four characters, shown in Settings so users can tell keys apart. |
| `created_by`, `created_at`, `updated_at` | Who added it and when. |

Both encryptions use the associated data `workspace:{id}:provider:{name}` (with a
`data-key:` prefix for the wrap), so a ciphertext copied to another workspace's row doesn't
decrypt. Any change to a stored value makes decryption fail instead of returning other text.

The master key is derived with HKDF-SHA256 from `COMPRESSO_CREDENTIALS_SECRET` (at least 32
characters) and the version number. The secret lives only in the environment (Secrets
Manager on AWS) and never in the database, so a database dump alone doesn't reveal keys.

## What the key is used for, and when it leaves the server

- **Adding or replacing**: the key is sent once to Anthropic (`GET /v1/models?limit=1`) to
  check it works. Keys not starting with `sk-ant-` are refused without being sent anywhere.
- **Using**: when a request asks for a Claude model or the Claude rewrite, the key is
  decrypted in memory and sent to Anthropic with that request. The Anthropic client for a
  key is kept in memory under the row's id and last-change time (at most 256, the least
  recently used closed first), so a replaced or deleted key is never used again.
- The key is never returned by the API, written to logs or audit events, or included in
  the account export (the export lists provider, hint and dates).
- Only a signed-in browser session can add, replace, delete or list keys. Developer API keys
  can't, but requests made with them use the workspace's key.

Calls made with a workspace's own key are billed by Anthropic to that account and don't use
the plan's `claude` allowance.

## Deleting

`DELETE /api/v1/credentials/anthropic` removes the row. Deleting the account removes it too.
Audit events `credential.add`, `credential.replace` and `credential.delete` record who did
it, never the key.

## When the master secret is missing or wrong

- Not set: the feature is off. Settings says so and `PUT` returns 503
  `credentials_not_configured`.
- Set, but a stored key can't be decrypted (the secret changed without keeping the old one,
  or the row was altered): the key shows as **can't be read** and Claude features fall back
  to the server's key, if any. The user adds the key again.

## Rotating the master secret

1. Generate a new secret (64 random characters) and set:
   - `COMPRESSO_CREDENTIALS_SECRET` = the new secret
   - `COMPRESSO_CREDENTIALS_KEY_VERSION` = previous version + 1
   - `COMPRESSO_CREDENTIALS_PREVIOUS_SECRETS` = `1:<old secret>` (comma-separated
     `version:secret` pairs for every version still in use)
2. Deploy. Stored keys stay readable; keys added or replaced from now on use the new version.
3. Old rows keep the old version until users replace them. Don't remove an old secret from
   `COMPRESSO_CREDENTIALS_PREVIOUS_SECRETS` while rows still use it:
   `SELECT key_version, count(*) FROM provider_credentials GROUP BY 1`. If you must drop it,
   those keys show as "can't be read" and their owners have to add them again.

On AWS the generated secret is in `<project>/<environment>/credentials-secret`. Terraform
writes it once and never changes it, so a rotation is done by editing the secret and the
task definition's environment by hand.

## Not built

- Keys for other providers (only Anthropic is supported).
- Automatic re-encryption of old rows after a rotation.
- Per-key spending limits: Anthropic's own console is where limits on the key are set.
