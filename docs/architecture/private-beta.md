# Private beta (Phase 8)

Phase 8 adds what is needed to run Compresso with a small group of invited users and learn
from them: invitations, feedback, measured token savings, an evaluation of the meaning
check, reliability fixes and a getting-started checklist.

Code: `apps/api/app/modules/beta/`, `apps/api/app/modules/verification/evaluation.py`,
`apps/web/features/beta/`.

## Invitations

`COMPRESSO_SIGNUP_MODE` decides who can create an account:

| Mode | Behaviour |
|---|---|
| `open` (default locally) | Anyone can sign up. Invitation codes are ignored. |
| `invite` (Terraform default) | New accounts need an invitation, by password signup and by Google/GitHub. Existing accounts sign in as usual. |

- An administrator creates an invitation under **Administration → Private beta**:
  - **Email**: optional, locks the invitation to one address.
  - **Number of uses**: 1–1000.
  - **Expiry**: 7–90 days, or never.
  - **Note**: optional.
- The response holds the code and a link `https://…/signup?invite=inv_…`. Both are shown
  **once**: only a SHA-256 hash of the code is stored. Compresso does not send email; the
  administrator sends the link themselves.
- The signup page shows an "Invitation code" field when signups are invite-only and fills
  it in from the link. Signing up with Google or GitHub carries the code through the
  signed OAuth state cookie.
- **Redeeming** checks that the invitation exists, isn't withdrawn or expired, has a place
  left and matches the email when one is set. It then takes a place with a single
  conditional `UPDATE … WHERE uses < max_uses`, so two signups can't both take the last
  place. A signup that fails later in the same request (for example, the email is already
  registered) rolls back and gives the place back.
- **Withdrawing** an invitation stops further use and keeps accounts already created with
  it. `users.invite_id` records which invitation an account used.
- Errors:
  - 403 `invite_required`: no code was given.
  - 422 `invite_invalid`: the message says why.
  - Over OAuth, the same two codes come back as `oauth_error=`.

## Feedback

- **Send feedback** in the sidebar sends a bug, idea or other message, with the page it
  was sent from.
- **Did this keep the meaning?** sits under the optimized text in the Result tab:
  - "Yes" sends a rating.
  - "No" also lets the user tick the edits that changed the meaning (their rule ids are
    stored) and add a note.
  - The original and optimized texts are attached **only if the user ticks the box**; it
    is off by default.
- Limits: 50 items per user per day. Messages up to 4,000 characters.
- Administrators read feedback under **Administration → Private beta**, filter it by status
  and kind, and mark it reviewed or closed (audited).
- Feedback is in the account export and is deleted with the account.

## Measured savings

Every call to `/optimize/text` or `/optimize/prompt`, from the web app or an API key,
writes one `optimization_events` row. The row holds **counts only, never the text**:

- where the request came from (web or API), mode, level, model, tokenizer and kind of count;
- number of characters;
- tokens of the original, of the rule-based result and of the result Compresso selected;
- edits proposed and edits applied by default;
- the verification verdict and Claude's status.

**Administration → Private beta → Measured savings** reports a window of 7–365 days:

- **Runs**: number of optimizations, workspaces, web vs. API, and how many used Claude.
- **Tokens saved**: computed over **exact counts only**. Estimated and unmeasured runs are
  counted separately, never mixed in.
- **Per run**: the median, p25 and p75 of the percentage saved, and the share of runs that
  saved nothing.
- **Breakdowns**: by level, by mode and by tokenizer.
- **Token totals**: different tokenizers count in different units, so token totals and the
  total percentage saved appear only for a group whose runs all used **one tokenizer**. A
  group that mixes tokenizers (usually "all", level and mode) shows only per-run
  percentages, which have no unit. The by-tokenizer rows always have totals.
- **What users kept**: results saved to History, which contain only the edits the user
  accepted. Reported as the median of each result's own percentage saved.

Percentiles use the newest 100,000 runs in the window, and the report says so when it hits
that limit. Rows older than `COMPRESSO_OPTIMIZATION_METRICS_RETENTION_DAYS` (default 365)
are deleted by the maintenance job. They are in the account export and are deleted with the
account.

Benchmark on the five sample texts used during development (gpt-4o tokenizer, Balanced):

| Sample | Before → after | Saved |
|---|---|---|
| Casual message | 47 → 32 | 31% |
| Email | 84 → 55 | 34% |
| ChatGPT-style prompt | 89 → 52 | 41% |
| System prompt | 133 → 119 | 10% |
| Academic paragraph | 72 → 55 | 23% |

These are development samples, not user data. The admin report is where real numbers come
from once beta users optimize their own texts.

## Semantic accuracy

Two sources, reported side by side under **Meaning accuracy**:

1. **User ratings**: how many results users said kept or changed the meaning, and which
   rules they flagged most.
2. **The labelled set**: `verification/data/meaning_cases.json` holds 70 pairs (30 that keep
   the meaning, 40 that change it), labelled by the developers. Each pair runs through the
   same deterministic check the optimizer uses for every edit.
   - Run it with `uv run python -m scripts.eval_meaning`.
   - `tests/test_beta.py::test_meaning_evaluation_floor` stops it getting worse.

Results now:

| | Before Phase 8 | Now |
|---|---|---|
| Meaning changes caught | 28 / 40 | **32 / 40** |
| False alarms on rewrites that keep the meaning | 5 / 30 | 5 / 30 |

Phase 8 added two kinds of fact to the check:

- **Hedges and quantifiers**: usually, often, sometimes, rarely, might, probably, almost,
  most, many, several, a few, few, some, all, and their synonyms. Dropping "usually" or
  "most" turns a tendency into a rule.
- **Order of steps**: before/prior to, after/following. "Back up after you deploy" is not
  "back up before you deploy". "Before (doing) anything else" is read as "first".

Both were checked against the optimizer: the benchmark above did not change.

What the check still **misses**, by design of a pattern-based check:

- opposite words (increased → decreased, passed → failed);
- swapped roles (the manager thanked the intern → the intern thanked the manager; from
  staging to production → from production to staging);
- a dropped step or instruction without a fact word ("Be polite but firm" → "Be polite");
- a name replaced at the start of a sentence (Alice → Bob), where a capital letter doesn't
  mark a name.

These are what the optional Claude meaning review is for. Its false alarms are rewrites that
drop "should", "when" or "not" while keeping the meaning ("must not exceed" → "at most").
They show as warnings or failures for a person to review, and the optimizer leaves those
edits unapplied.

## Reliability

- Load test (`scripts/loadtest.py`, 10 concurrent clients, local SQLite, one process):
  - `/analyze`: p50 23 ms, p95 289 ms.
  - `/optimize/text`: p50 393 ms, p95 447 ms.
  - No server errors. Requests above the per-key limit got 429 as designed.
- The web app now has error pages (`app/error.tsx`, `app/workspace/error.tsx`). A rendering
  failure shows "Try again" and a reference instead of a blank page.
- Error tracking was not built in Phase 8. Phase 9 records server and browser errors in the
  database and shows them under Administration → Operations
  ([administration](../guides/administration.md#operations)). No outside error-tracking
  service is connected.

## Onboarding

- **Getting started** on the Overview page lists five steps: count tokens, optimize, save a
  result, compare models, use a project. It also lists two optional steps: create an API
  key, add an Anthropic key.
- Each step is marked done from what the account has actually done (usage counters, saved
  results, projects, keys), not from clicks on the checklist.
- **Hide** stores the choice on the account; **Show getting started** brings it back.
- The editor has **Try a sample text / prompt** when it is empty. The samples are inputs
  only: every count and edit shown for them is computed live.

## Not built

- Sending invitation emails (there is no email service).
- A waitlist or request-an-invite form.
- In-product replies to feedback.
- An error-tracking service.
