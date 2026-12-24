# Optimization levels and modes

## Levels

Levels are cumulative: Balanced includes everything Conservative does, Aggressive
includes both.

| Level | What it changes | Example |
|---|---|---|
| **Conservative** | Phrases with an exact plain equivalent, redundant pairs, extra whitespace. | "in order to" → "to"; "prior to" → "before"; "each and every" → "every" |
| **Balanced** | Noun phrases hiding a verb, near-exact equivalents, framing phrases, opening fillers. In prompt mode also politeness and request framing. | "make a decision" → "decide"; "it is important to note that" → removed; "I would like you to summarize" → "Summarize" |
| **Aggressive** | Intensifiers (never after a negation), repeated sentences; in prompt mode, closing courtesies. | "very important" → "important" |

Start with **Balanced**. Use **Conservative** for legal, medical or contractual text where
even near-equivalents matter; **Aggressive** for drafts and prompts where tone doesn't.

Whatever the level, these are never edited: numbers, quantities and units, dates and
times, names, links, email addresses, code, placeholders such as `{name}`, `{{x}}`,
`${x}`, `[NAME]` or `%s`, XML/HTML tags, and quotations.

Each edit is kept only if it passes its [checks](verification.md) and saves at least one
token with the chosen model's tokenizer. The result can therefore differ between models:
a phrase that is two tokens for one tokenizer can be one for another.

## Modes

- **Text** is for writing people read: emails, documents, reports.
- **Prompt** is for instructions you send to a model. It also protects indented code,
  JSON or YAML blocks, sections in tags such as `<example>`, `<schema>` or `<output>`, and
  the paragraph after headings such as "Example:" or "Output format:", and removes
  politeness and request framing that models don't need.

## Claude rewrite

Optional, and only with an Anthropic key. Claude proposes a rewrite at the same level; the
rewrite is split into word-level edits that are checked one by one like rule edits, and
a second, separate Claude call reviews the whole result for changes in meaning. Edits that
fail start rejected and are flagged. A rewrite is selected only if it is shorter and
nothing in it failed.

## How much it saves

It depends on how wordy the text is. On the benchmark texts in the repository, Balanced
saved between 10% and 41% with GPT-4o's tokenizer; plain, already-concise text may save
nothing, and Compresso will say so rather than force edits. Measured savings across real
use are reported to administrators (see [administration](administration.md)).
