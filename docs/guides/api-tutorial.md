# API tutorial

Everything the web app does with a text, code can do over HTTPS with an API key. There is
no client library yet: these examples use plain HTTP, which works from any language.

## 1. Create a key

In the web app open **Developer API → Create key**. The full key (`cmp_…`) is shown once;
keep it in a secret store or an environment variable:

```bash
export COMPRESSO_API_KEY=cmp_...
export COMPRESSO_URL=http://localhost:3000   # your Compresso server
```

Keys are for server-side code. Don't put one in a web page or a mobile app.

## 2. Count tokens

```bash
curl -s "$COMPRESSO_URL/api/v1/analyze" \
  -H "Authorization: Bearer $COMPRESSO_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"text": "Hello world", "models": ["gpt-4o", "gemini-2.5-flash"]}'
```

`results` has one entry per model with `status` (`ok`, or `unavailable` with a reason),
`token_count`, `count_kind` and the tokens. Model ids come from `GET /api/v1/models`, which
needs no key.

## 3. Optimize a text

```bash
curl -s "$COMPRESSO_URL/api/v1/optimize/text" \
  -H "Authorization: Bearer $COMPRESSO_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"text": "In order to plan the launch, we met prior to the review. Please make a decision by Friday.",
       "model": "gpt-4o", "level": "balanced"}'
```

The response (abridged):

```json
{
  "model_id": "gpt-4o",
  "tokenizer_id": "openai/o200k_base",
  "count_kind": "exact_local",
  "original_tokens": 21,
  "selected": 0,
  "candidates": [
    {
      "source": "rules",
      "text": "To plan the launch, we met before the review. Please decide by Friday.",
      "token_count": 16,
      "edits": [
        { "start": 0, "end": 11, "original": "In order to", "replacement": "To",
          "reason": "“in order to” means “to”", "tokens_saved": 2, "default_accepted": true }
      ],
      "verification": { "verdict": "passed", "checks": [ ... ] }
    }
  ],
  "llm": { "status": "not_requested" }
}
```

`candidates[selected].text` is the recommended result. To apply only some edits, apply
the ones you want from `edits`: `start` and `end` are **UTF-16** offsets into the original
(JavaScript string indices; in Python, see below). Use `/optimize/prompt` for prompts,
and `"use_llm": true` to ask for a Claude rewrite as well (needs an Anthropic key on the
server or in your workspace).

## Python

```python
import os
import requests

URL = os.environ["COMPRESSO_URL"]
HEADERS = {"Authorization": f"Bearer {os.environ['COMPRESSO_API_KEY']}"}

r = requests.post(
    f"{URL}/api/v1/optimize/text",
    headers=HEADERS,
    json={"text": "In order to plan, we met prior to the launch.", "model": "gpt-4o",
          "level": "balanced"},
    timeout=60,
)
if r.status_code != 200:
    error = r.json()["error"]
    raise SystemExit(f"{error['code']}: {error['message']} (request {error['request_id']})")

result = r.json()
best = result["candidates"][result["selected"]]
print(result["original_tokens"], "→", best["token_count"], best["verification"]["verdict"])
print(best["text"])


def utf16_slice(text: str, start: int, end: int) -> str:
    """Offsets in responses count UTF-16 code units; convert for Python strings."""
    encoded = text.encode("utf-16-le")
    return encoded[start * 2 : end * 2].decode("utf-16-le")
```

## JavaScript (Node 18+)

```js
const res = await fetch(`${process.env.COMPRESSO_URL}/api/v1/optimize/prompt`, {
  method: "POST",
  headers: {
    Authorization: `Bearer ${process.env.COMPRESSO_API_KEY}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify({
    text: "I would like you to summarize the report. It is important to note that the totals are final.",
    model: "gpt-4o",
    level: "balanced",
  }),
});
const body = await res.json();
if (!res.ok) throw new Error(`${body.error.code}: ${body.error.message}`);
const best = body.candidates[body.selected];
console.log(body.original_tokens, "→", best.token_count, best.text);
```

## Check a rewrite

Already have a shorter version? `POST /api/v1/verify` checks it against the original and
counts both:

```bash
curl -s "$COMPRESSO_URL/api/v1/verify" \
  -H "Authorization: Bearer $COMPRESSO_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"original": "Do not deploy before 9:00.", "optimized": "Deploy before 9:00.", "model": "gpt-4o"}'
```

The verdict is `failed`: the negation was lost.

## Compare models

```bash
curl -s "$COMPRESSO_URL/api/v1/compare" \
  -H "Authorization: Bearer $COMPRESSO_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"original": "In order to plan, we met prior to the launch.",
       "optimized": "To plan, we met before the launch.",
       "models": ["gpt-4o", "gemini-2.5-flash"]}'
```

Each model is counted with its own tokenizer, with the input cost at its list price.

## Errors and limits

Errors have one shape: `{"error": {"code", "message", "details", "request_id"}}`. Quote the
`request_id` when you ask for help. The codes are listed in [troubleshooting](troubleshooting.md).

- `429 rate_limited`: too many requests this minute (60 per key by default). Wait and retry.
- `429 quota_exceeded`: the workspace reached its plan's monthly limit; `details.resets_at`
  says when it resets.
- Texts are limited to 100,000 characters by default (`413 payload_too_large`).

What a key can and can't do, and what is recorded about each request:
[public API](../api/public-api.md). Every endpoint's schema: `/api/docs` on your server.
