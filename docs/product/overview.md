# Product overview

**Same meaning. Fewer tokens.**

Every model provider charges by the token, and each counts tokens differently. Compresso
answers two questions about a text: *what does it cost with this model*, and *how can it
say the same thing in fewer tokens*.

## What it does

- **Counts tokens** with each model's own tokenizer: OpenAI and Gemini tokenizers run on the
  server; Llama tokenizers do once installed; Claude counts come from Anthropic's
  counting API when you ask for them. Each count says how it was produced. See
  [models](../guides/models.md).
- **Shows where the tokens go**: tokens drawn over the text, the most expensive words and
  repeated phrases.
- **Suggests edits**: wordy phrases, hidden verbs, filler and repetition, at three
  [levels](../guides/optimization-levels.md). Numbers, dates, names, code, links,
  placeholders and quotations are never edited. With an Anthropic key, Claude can also
  propose a rewrite, which is checked edit by edit like the rules are.
- **Checks every edit** for lost negations, numbers, dates, conditions, constraints and
  formats, and drops edits that fail. See [meaning checks](../guides/verification.md).
- **Measures the savings** with the chosen tokenizer. An edit that is shorter in
  characters but saves no tokens is dropped.
- **Compares models**: the same text's count and input cost across models, each counted
  with its own tokenizer.
- **Keeps results you save**, grouped in projects, and lets you export or delete
  everything.
- **Works from code**: an [API](../guides/api-tutorial.md) with keys and usage reporting.

## What it does not do

- It does not rewrite your text behind your back. You review every edit.
- It does not prove that two texts mean the same thing. The checks catch specific kinds
  of change; they are measured on a labelled set, and the numbers are published in
  [private beta → semantic accuracy](../architecture/private-beta.md#semantic-accuracy).
- It does not estimate. When a count can't be made exactly (for example a Claude model
  without an Anthropic key), Compresso says it is unavailable rather than guessing.
- It does not compare token counts across different tokenizers as if they were the same
  unit; comparisons across models are of cost.
- It does not use your text to train models.
- Rule-based edits are English only.

## Status

Compresso is in beta: free to use within the [plan limits](../guides/administration.md#plans),
with no payments. Higher limits are assigned by the server's administrators.
