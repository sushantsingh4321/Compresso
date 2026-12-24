# Meaning checks

Compresso's rule is that an edit may make a text shorter, never different. Two layers check
that.

## The deterministic check (always on)

Each edit, and the whole result, is compared with the original for these kinds of fact:

| Kind | Examples | If it is lost |
|---|---|---|
| Negations | not, never, no, without, don't | fails |
| Numbers | 3, three, 1,000, 25% | fails |
| Quantities and units | 5 GB, 10 ms, $20 | fails |
| Dates and times | 24 December, Friday, 09:00 | fails |
| Names | capitalized words not at the start of a sentence | warning if added |
| Conditions and order | if, unless, only when, before, after | fails |
| Constraints | must, at most, no more than, exactly | fails |
| Hedges and quantifiers | usually, may, most, some, all | fails |
| Output formats | JSON, a table, bullet points | warning if added |
| Literal spans | links, email addresses, code, placeholders, tags, quotations | fails |

Equivalent wordings count as the same fact: "don't" and "do not", "in the event that" and
"if", "five" and "5". A fact that survives but appears fewer times is a warning.

The verdict is **passed**, **warning** or **failed**, the worst of the categories. A rule
edit that fails its check is never suggested; an edit from a Claude rewrite that fails
starts rejected and is flagged.

### How well it works

On a labelled set of 70 pairs in the repository, it catches **32 of 40** changes in meaning
and raises a false alarm on **5 of 30** rewrites that keep it. The set, how to run it, and
what it misses are in [private beta → semantic accuracy](../architecture/private-beta.md#semantic-accuracy).
In short, it does not notice opposite words (increased → decreased), swapped roles, or a
dropped instruction that holds no fact word.

**This is pattern matching. It catches lost or changed facts; it does not prove two texts
mean the same thing.** Read the edits.

## The Claude review (optional)

With Claude rewrite on, a separate Claude call compares the original and the result and
lists any change in meaning it finds, with the passage. A result with a reported change is
not selected automatically. The review reads meaning, so it covers what patterns miss, but
it is a model's judgement, not a proof, and it sometimes flags harmless edits.

## Checking your own rewrite

`POST /api/v1/verify` runs the same checks on any pair of texts and returns exact counts for
both. See the [API tutorial](api-tutorial.md#check-a-rewrite).
