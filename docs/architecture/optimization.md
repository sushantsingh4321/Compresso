# Optimization and verification (Phase 2)

Compresso suggests edits; it never silently rewrites. Every suggestion is an
independent edit against the original text that a person can accept or reject, with
the tokens it saves and the result of checking it.

## Pipeline

```
text ──► protected spans ──► rule edits ──► per-edit check ──► per-edit token savings ──┐
   │                                                                                     ├─► candidates ──► verification ──► ranking
   └──(opt-in)──► Claude rewrite ──► word-level diff ──► per-edit check + savings ──► Claude meaning review ┘
```

Code: `apps/api/app/modules/optimization/` (engine, rules, protection, Claude client,
service) and `apps/api/app/modules/verification/` (fact extraction and comparison).

### 1. Protected spans (`protect.py`)

Never edited: numbers, quantities and units, dates and times, links, email addresses,
inline and fenced code, placeholders (`{x}`, `{{x}}`, `${x}`, `[[x]]`, `[NAME]`, `%s`),
XML/HTML tags and quotations. Prompt mode also protects indented code, runs of
JSON/YAML-looking lines, `<example>`/`<schema>`/`<output>`-style tagged sections, and
the paragraph after an "Example:" / "Output format:" heading.

### 2. Rule edits (`rules.py`, `engine.py`)

A curated library of phrase-level substitutions, each with an id, a level, a category
and a reason shown to the user:

| Level | Adds |
|---|---|
| Conservative | Wordy phrases with an exact plain equivalent ("in order to" → "to", "prior to" → "before"), redundant pairs ("each and every", "end result"), whitespace. |
| Balanced | Noun phrases hiding a verb ("make a decision" → "decide"), near-exact equivalents ("as well as" → "and"), framing phrases ("it is important to note that"), opening fillers; in prompt mode, politeness and request framing ("please", "I would like you to"). |
| Aggressive | Intensifiers ("very", "really", never after a negation), repeated sentences, closing courtesies in prompts. |

Levels are cumulative. The engine keeps case ("In order to" → "To"), capitalizes the
word that starts a sentence after a deletion, never lets two edits overlap, and never
edits a protected span.

**Every rule edit is checked on its own**: the sentence around it must keep the same
negations, numbers, quantities, dates, conditions, constraints, formats and literal
spans, or the edit is dropped (`skipped_failed_check`). Names are left to the
full-text check because whether a word is a name depends on the whole text.

### 3. Measured savings

With a tokenizer that runs locally (OpenAI, Gemini, Llama), each edit's savings are
measured by tokenizing the surrounding sentence with and without it. Edits that save no
tokens with that tokenizer are dropped (`skipped_no_savings`): a rewrite that is shorter
in characters can cost the same number of tokens. The headline counts are exact
full-text counts of the original and the result. Per-edit numbers are measured in
context and can differ by a token from the full-text difference when edits are
adjacent, which is why the UI recounts the full text after every decision.

Claude models count through Anthropic's API, so per-edit savings are not measured for
them (`tokens_saved: null`); the full-text counts are, when credentials exist.

### 4. Claude rewrite (opt-in, `llm.py`)

When an Anthropic key is available (the workspace's own key from Settings, else the
server's `COMPRESSO_ANTHROPIC_API_KEY`; see [provider keys](../security/provider-keys.md))
and the user turns on **Claude rewrite**, the
text goes to `claude-opus-5-5` (configurable: `COMPRESSO_OPTIMIZER_LLM_MODEL`) through
the official SDK with structured output, adaptive thinking and server-side refusal
fallback. The text is wrapped as data, not instructions; protected spans are listed for
verbatim copying.

The rewrite is not trusted. It is converted into word-level edits against the original
and each edit is checked like a rule edit; edits that fail start rejected and are
flagged. A second, independent Claude call reviews the meaning of the result and lists
any change it finds.

### 5. Verification (`verification/`)

Deterministic extraction of negations, numbers (digits and number words, normalized),
quantities and units, dates and times, names, conditions (including the order words
before/after), constraints and comparators, hedges and quantifiers (usually, most, may,
all…), output formats, links, email addresses, code, placeholders, markup and quotations.
How often it catches a changed meaning is measured on a labelled set; see
[private beta → semantic accuracy](private-beta.md#semantic-accuracy).
Equivalent phrasings normalize to the same value ("don't" = "do not", "in the event
that" = "if", "five" = "5", "1,000" = "1000").

Per category: a value that disappears or appears fails (names and formats added are
warnings); a value that survives but appears fewer times is a warning. The verdict is
the worst category. **This is pattern matching, and the UI says so**: it catches lost
or changed facts; it does not prove equivalence. The Claude review covers meaning when
it ran.

### 6. Ranking

A candidate is eligible when its verification did not fail, its Claude review (if any)
found no change in meaning, and — for a Claude rewrite — none of its edits was flagged
(a partly applied rewrite may not read coherently). Among eligible candidates the one
with the fewest tokens wins; ties go to the deterministic result. When counts are
unavailable the deterministic result is preferred.

## Review in the UI

`apps/web/features/optimize/`: the Optimized pane shows the inline diff; selecting an
edit opens its reason, category, measured savings and any issues, with Accept / Reject
and Previous / Next. Accept all, Reject all, Reset (back to the suggested selection),
Undo and Redo work on the whole set. Every change of selection is recounted exactly and
re-verified through `POST /api/v1/verify`. "Use this text" moves the result into the
editor.

## Known limits

- Rule coverage is English only. Other languages get whitespace edits and, when
  configured, Claude rewrites.
- Name detection is heuristic (capitalized words not at a sentence start).
- Per-edit savings are measured in the surrounding sentence, not the whole text.
- Optimization results are not stored yet; history arrives in Phase 3.
