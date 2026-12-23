# Model comparison, cost and history (Phase 3)

## Prices (`apps/api/app/modules/pricing/prices.py`)

Only prices read from the provider's own pricing page are listed, each with its source
URL and the date it was read (2026-12-23):

| Provider | Source | Models with a listed price |
|---|---|---|
| OpenAI | developers.openai.com/api/docs/pricing (standard tier) | GPT-4.1, GPT-4o |
| Google | aistudio.google.com/docs/pricing (paid tier) | Gemini 3.1 Pro (preview, 200K-token tier), 3.1 Flash-Lite, 3 Flash (preview), 2.5 Flash-Lite |
| Anthropic | platform.claude.com/docs/en/about-claude/pricing | Opus 5.5, Sonnet 5.5, Haiku 5.5 (100K-token tier), Fable 5.2 |

GPT-5, o3, o4-mini, GPT-4, GPT-3.5 Turbo, Gemini 3.5 Flash, 3 Pro, 2.5 Pro, 2.5 Flash
and 2.0 Flash were not on their provider's current pricing page, and Llama models are
open-weight, so they have no price: the API says why, and the UI asks the user for one.
Batch, cached, priority and other discounted rates are not applied. To update prices,
re-read the sources, edit the table and `CHECKED_ON`.

## Comparison

`POST /api/v1/compare` counts the original and the optimized text with each model's
own tokenizer. Token counts from different tokenizers are different units, so the UI
never ranks models by token count; it ranks them by the money saved, which is
comparable. Costs are input-only: shortening a prompt does not change the length of
the answer. Models sharing a tokenizer are counted once.

The **Models & cost** tab in the Optimized pane shows each model's counts, its listed
input price (or a price the user enters, which overrides it), and the monthly input
cost before and after for a number of requests per month the user sets.

## History

Results are stored only when the user presses **Save** (`optimization_runs` table,
migration `0990394a2fb9`). The server recounts both texts with the model's tokenizer
and re-runs the verification, so stored numbers never come from the client. Runs
belong to the user's personal workspace; another workspace's run id returns 404.
Users can delete one run or all of them.

The Overview page derives its metrics from saved runs only: count, average reduction
(the mean of each run's percentage, which is comparable across tokenizers), input cost
saved at list prices (runs without a listed price are counted separately and left
out), and token totals per model (never summed across tokenizers).

## Known limits

- Prices are a snapshot; they are not refreshed automatically.
- Saved-run text is stored in plain text in the database; encryption at rest is the
  database's (Phase 7 deployment) and retention controls arrive in Phase 4.
