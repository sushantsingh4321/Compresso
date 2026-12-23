"""Turn a text into a list of independent, non-overlapping edits.

Edits are expressed against the original text so a person can accept or reject each
one. Every edit is checked on its own: the sentence around it must keep the same
negations, numbers, dates, conditions, constraints and literal spans, or it is dropped
(rule edits) or flagged (model rewrites).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from functools import cache
from itertools import pairwise
from pathlib import Path
from typing import Literal

import regex

from app.modules.optimization.protect import Mode, SpanIndex, protected_spans
from app.modules.optimization.rules import Category, Level, Rule, rules_for
from app.modules.verification.check import CRITICAL, Status, compare
from app.modules.verification.facts import FactKind

Source = Literal["rules", "llm"]

#: Names are left out of the per-edit check: whether a capitalized word is a name
#: depends on the whole text (see facts._names), so a sentence-sized window misjudges
#: it. The full-text verification still checks names.
EDIT_CHECK_KINDS = CRITICAL - {FactKind.NAME}

WINDOW_CHARS = 300


@dataclass
class Edit:
    start: int
    end: int
    original: str
    replacement: str
    source: Source
    category: Category
    level: Level | None
    reason: str
    rule_id: str | None = None
    issues: list[str] = field(default_factory=list)
    #: Set on a deletion that starts a sentence: the next word must be capitalized.
    capitalize_next: bool = False
    #: Other replacements to measure; the one that saves the most tokens is kept.
    alternatives: list[str] = field(default_factory=list)
    #: Suggested but not applied until the user accepts it (dictionary synonyms, whose
    #: sense cannot be checked against the sentence).
    needs_review: bool = False

    @property
    def safe(self) -> bool:
        return not self.issues

    @property
    def default_accepted(self) -> bool:
        return self.safe and not self.needs_review


# --- helpers -----------------------------------------------------------------------

_LIST_PREFIX = regex.compile(r"[ \t]*(?:[-*+•>]|\d+[.)])?[ \t]*")


def at_sentence_start(text: str, pos: int) -> bool:
    line_start = text.rfind("\n", 0, pos) + 1
    if _LIST_PREFIX.fullmatch(text, line_start, pos):
        return True
    j = pos - 1
    while j >= 0 and text[j] in " \t":
        j -= 1
    return j < 0 or text[j] in ".!?"


def match_case(original: str, replacement: str) -> str:
    if not replacement:
        return replacement
    letters = [c for c in original if c.isalpha()]
    if len(letters) > 1 and all(c.isupper() for c in letters):
        return replacement.upper()
    if original[:1].isupper():
        return replacement[:1].upper() + replacement[1:]
    return replacement


def window(text: str, start: int, end: int) -> tuple[int, int]:
    """The sentence-sized span around an edit, used to measure and check it."""
    line_start = text.rfind("\n", 0, start) + 1
    line_end = text.find("\n", end)
    line_end = len(text) if line_end == -1 else line_end
    ws = max(line_start, start - WINDOW_CHARS)
    we = min(line_end, end + WINDOW_CHARS)
    if ws > line_start:
        space = text.find(" ", ws, start)
        ws = space + 1 if space != -1 else ws
    if we < line_end:
        space = text.rfind(" ", end, we)
        we = space if space != -1 else we
    return ws, we


def apply_in(text: str, ws: int, we: int, edit: Edit) -> str:
    return text[ws : edit.start] + edit.replacement + text[edit.end : we]


def apply(text: str, edits: list[Edit]) -> str:
    out: list[str] = []
    pos = 0
    for e in sorted(edits, key=lambda e: e.start):
        out.append(text[pos : e.start])
        out.append(e.replacement)
        pos = e.end
    out.append(text[pos:])
    return "".join(out)


def check_edit(text: str, edit: Edit) -> list[str]:
    ws, we = window(text, edit.start, edit.end)
    before = text[ws:we]
    after = apply_in(text, ws, we, edit)
    result = compare(before, after, EDIT_CHECK_KINDS)
    return [] if result.verdict is Status.PASSED else result.issues


class _Taken:
    def __init__(self, n: int) -> None:
        self._mask = bytearray(n + 1)

    def free(self, start: int, end: int) -> bool:
        return not any(self._mask[start : max(end, start + 1)])

    def take(self, start: int, end: int) -> None:
        self._mask[start : max(end, start + 1)] = b"\x01" * (max(end, start + 1) - start)


# --- rule edits ----------------------------------------------------------------------


def _rule_edit(text: str, rule: Rule, m: regex.Match[str], protected: SpanIndex) -> Edit | None:
    start, end = m.span()
    if rule.deletes:
        replacement = ""
        n = len(text)
        # Deleting a phrase that sits between spaces would leave two spaces.
        if end < n and text[end] in " \t" and (start == 0 or text[start - 1] in " \t\n"):
            while end < n and text[end] in " \t":
                end += 1
        if (end == n or text[end] == "\n") and start > 0 and text[start - 1] in " \t":
            while start > 0 and text[start - 1] in " \t":
                start -= 1
        # Deleting the first words of a sentence: the word that now starts it is
        # capitalized once every edit is chosen (see _capitalize), because the next
        # word may itself be deleted or replaced by another edit.
        capitalize = at_sentence_start(text, start)
    else:
        replacement = match_case(m.group(0), m.expand(rule.replacement))
        capitalize = False
    original = text[start:end]
    if replacement == original or start == end:
        return None
    return Edit(
        start=start,
        end=end,
        original=original,
        replacement=replacement,
        source="rules",
        category=rule.category,
        level=rule.level,
        reason=rule.reason,
        rule_id=rule.id,
        capitalize_next=capitalize,
    )


def _capitalize(text: str, edits: list[Edit], protected: SpanIndex) -> list[Edit]:
    """Capitalize the word that starts a sentence after its first words were deleted.

    A deletion followed directly by another edit is merged with it into one edit, so
    "Please make sure that you handle" becomes one "Handle", not "handle".
    """
    out: list[Edit] = []
    i = 0
    edits = sorted(edits, key=lambda e: e.start)
    while i < len(edits):
        e = edits[i]
        while e.capitalize_next:
            nxt = edits[i + 1] if i + 1 < len(edits) else None
            if nxt is not None and nxt.start == e.end:
                i += 1
                replacement = nxt.replacement
                merged = Edit(
                    start=e.start,
                    end=nxt.end,
                    original=text[e.start : nxt.end],
                    replacement=replacement[:1].upper() + replacement[1:],
                    source="rules",
                    category=e.category,
                    level=max(
                        (lv for lv in (e.level, nxt.level) if lv is not None),
                        key=lambda lv: lv.rank,
                        default=None,
                    ),
                    reason=f"{e.reason}; {nxt.reason}",
                    rule_id=e.rule_id,
                    capitalize_next=not replacement,
                )
                e = merged
                continue
            end = e.end
            if end < len(text) and text[end].islower() and not protected.contains(end):
                e = Edit(
                    start=e.start,
                    end=end + 1,
                    original=text[e.start : end + 1],
                    replacement=e.replacement + text[end].upper(),
                    source=e.source,
                    category=e.category,
                    level=e.level,
                    reason=e.reason,
                    rule_id=e.rule_id,
                )
            e.capitalize_next = False
        out.append(e)
        i += 1
    return out


_SPACES = regex.compile(r"(?<=\S)[ \t]{2,}(?=\S)")
_TRAILING = regex.compile(r"[ \t]+(?=\n)|[ \t]+\Z")
_BLANK_LINES = regex.compile(r"\n[ \t]*\n(?:[ \t]*\n)+")


def _whitespace_edits(text: str) -> list[Edit]:
    edits: list[Edit] = []
    for m in _SPACES.finditer(text):
        edits.append(_ws(m, " ", "whitespace.spaces", "repeated spaces"))
    for m in _TRAILING.finditer(text):
        edits.append(_ws(m, "", "whitespace.trailing", "spaces at the end of a line"))
    for m in _BLANK_LINES.finditer(text):
        edits.append(_ws(m, "\n\n", "whitespace.blank_lines", "more than one blank line"))
    return edits


def _ws(m: regex.Match[str], replacement: str, rule_id: str, reason: str) -> Edit:
    return Edit(
        start=m.start(),
        end=m.end(),
        original=m.group(0),
        replacement=replacement,
        source="rules",
        category=Category.WHITESPACE,
        level=Level.CONSERVATIVE,
        reason=f"Collapses {reason}",
        rule_id=rule_id,
    )


_SENTENCE = regex.compile(r"[^\n.!?]*[^\s.!?][^\n.!?]*[.!?]+(?=\s|$)")


def _duplicate_sentence_edits(text: str) -> list[Edit]:
    seen: set[str] = set()
    edits: list[Edit] = []
    for m in _SENTENCE.finditer(text):
        sentence = m.group(0).strip()
        key = regex.sub(r"\s+", " ", sentence.lower()).rstrip(".!? ")
        if len(key.split(" ")) < 4:
            continue
        if key not in seen:
            seen.add(key)
            continue
        start = m.start() + (len(m.group(0)) - len(m.group(0).lstrip()))
        end = m.end()
        # Take the space that separated it from the next sentence, or the previous one.
        while end < len(text) and text[end] in " \t":
            end += 1
        if end == len(text) or text[end] == "\n":
            while start > 0 and text[start - 1] in " \t":
                start -= 1
            # A sentence that is its whole line goes with the line break before it.
            if start > 0 and text[start - 1] == "\n":
                start -= 1
        edits.append(
            Edit(
                start=start,
                end=end,
                original=text[start:end],
                replacement="",
                source="rules",
                category=Category.DUPLICATE,
                level=Level.AGGRESSIVE,
                reason="The same sentence appears earlier in the text",
                rule_id="duplicate.sentence",
            )
        )
    return edits


#: A question that is really a request: "Can you please help me write a function?"
_REQUEST_QUESTION = regex.compile(
    r"(?:(?:can|could|would|will)[ \t]+you[ \t]+(?:please[ \t]+)?(?:kindly[ \t]+)?"
    r"(?:be[ \t]+able[ \t]+to[ \t]+)?"
    r"|(?:is[ \t]+it[ \t]+possible|would[ \t]+it[ \t]+be[ \t]+possible)"
    r"[ \t]+for[ \t]+you[ \t]+to[ \t]+)"
    r"(?:please[ \t]+)?(?:help[ \t]+me[ \t]+(?=(?:write|create|build|make|generate|draft|design|fix"
    r"|debug|plan|outline|summari[sz]e|translate|rewrite|improve|optimi[sz]e|refactor|review|edit"
    r"|compose|prepare|develop|implement)\b))?"
    r"(?P<rest>[^?\n]+)\?",
    regex.I,
)


def _request_question_edits(text: str, mode: Mode, level: Level) -> list[Edit]:
    """Turn a polite question into the instruction it stands for (prompts, Balanced+).

    The edit covers the whole sentence; the rest of the sentence is optimized with the
    same rules, so accepting this one edit gives the fully optimized instruction.
    """
    if mode is not Mode.PROMPT or level is Level.CONSERVATIVE:
        return []
    edits: list[Edit] = []
    for m in _SENTENCE.finditer(text):
        lead = len(m.group(0)) - len(m.group(0).lstrip())
        start = m.start() + lead
        q = _REQUEST_QUESTION.fullmatch(text, start, m.end())
        if q is None:
            continue
        rest = q.group("rest")
        inner, _ = propose(rest, mode, level, questions=False)
        body = apply(rest, inner).strip()
        if not body:
            continue
        replacement = body[0].upper() + body[1:] + "."
        edits.append(
            Edit(
                start=start,
                end=m.end(),
                original=text[start : m.end()],
                replacement=replacement,
                source="rules",
                category=Category.REQUEST,
                level=Level.BALANCED,
                reason="A polite question that asks for the same thing as the instruction",
                rule_id="request.question",
            )
        )
    return edits


SYNONYMS_PATH = Path(__file__).parent / "data" / "synonyms.json"


@dataclass(frozen=True)
class SynonymEntry:
    pos: str
    #: "high": the word's main sense, shared by the synonym. "medium": cheaper in some
    #: sense of the word; offered only at Aggressive.
    confidence: str
    options: tuple[str, ...]


@cache
def synonyms() -> dict[str, SynonymEntry]:
    """Word form or phrase -> cheaper synonyms, built by scripts/build_synonyms.py."""
    entries = json.loads(SYNONYMS_PATH.read_text())["entries"]
    return {form: SynonymEntry(e["pos"], e["c"], tuple(e["to"])) for form, e in entries.items()}


@cache
def _longest_entry() -> int:
    return max(len(form.split(" ")) for form in synonyms())


_WORD = regex.compile(r"(?<![\w'\u2019\-])[A-Za-z]+(?![\w'\u2019\-])")
_SPACE = regex.compile(r"[ \t]+")


def _synonym_edits(text: str, mode: Mode, level: Level) -> list[Edit]:
    """Word and phrase swaps from the WordNet table (text mode, Balanced and Aggressive).

    The longest phrase wins ("take into account" before "account"). Prompts are left
    alone: a model may treat a term precisely. Capitalized words in mid-sentence are
    treated as names and skipped.
    """
    if mode is not Mode.TEXT or level is Level.CONSERVATIVE:
        return []
    allowed = {"high"} if level is Level.BALANCED else {"high", "medium"}
    table = synonyms()
    longest = _longest_entry()
    words = list(_WORD.finditer(text))
    edits: list[Edit] = []
    i = 0
    while i < len(words):
        match: tuple[int, SynonymEntry] | None = None
        for n in range(min(longest, len(words) - i), 0, -1):
            span = words[i : i + n]
            if any(not _SPACE.fullmatch(text, a.end(), b.start()) for a, b in pairwise(span)):
                continue
            entry = table.get(" ".join(w.group(0).lower() for w in span))
            if entry is not None and entry.confidence in allowed:
                match = (n, entry)
                break
        if match is None:
            i += 1
            continue
        n, entry = match
        span = words[i : i + n]
        i += n
        first = span[0].group(0)
        if any(w.group(0)[0].isupper() for w in span[1:]):
            continue
        if first[0].isupper() and not at_sentence_start(text, span[0].start()):
            continue
        if len(first) > 1 and first.isupper():
            continue
        start, end = span[0].start(), span[-1].end()
        original = text[start:end]
        replacements = [match_case(first, o) for o in entry.options]
        sure = entry.confidence == "high"
        edits.append(
            Edit(
                start=start,
                end=end,
                original=original,
                replacement=replacements[0],
                source="rules",
                category=Category.SYNONYM,
                level=Level.BALANCED if sure else Level.AGGRESSIVE,
                reason=(
                    f"WordNet lists “{entry.options[0]}” as a synonym of this {entry.pos}"
                    + (" in its main sense." if sure else " in one of its senses.")
                    + " Check that it fits this sentence before accepting."
                ),
                rule_id="synonym.wordnet" if sure else "synonym.wordnet.broad",
                alternatives=replacements[1:],
                needs_review=True,
            )
        )
    return edits


def propose(
    text: str, mode: Mode, level: Level, *, questions: bool = True
) -> tuple[list[Edit], int]:
    """Edits for this text, and how many rule matches were dropped by their check."""
    protected = SpanIndex(protected_spans(text, mode))
    taken = _Taken(len(text))
    edits: list[Edit] = []
    failed = 0

    def consider(edit: Edit | None, check: bool = True) -> None:
        nonlocal failed
        if edit is None:
            return
        if protected.overlaps(edit.start, edit.end) or not taken.free(edit.start, edit.end):
            return
        if check and check_edit(text, edit):
            failed += 1
            return
        taken.take(edit.start, edit.end)
        edits.append(edit)

    if level is Level.AGGRESSIVE:
        # A repeated sentence is removed whole, so its facts are not lost: the
        # identical sentence earlier in the text still states them. Only at Aggressive:
        # a repeat can be a step ("Back up first. Deploy. Back up first.").
        for edit in _duplicate_sentence_edits(text):
            consider(edit, check=False)
    if questions:
        for edit in _request_question_edits(text, mode, level):
            consider(edit)
    # Every rule's matches together, longest first, so the most specific phrase wins
    # whichever rule it comes from ("I am writing this email in order to inform you
    # that" before "in order to").
    matches = [(rule, m) for rule in rules_for(mode, level) for m in rule.pattern.finditer(text)]
    matches.sort(key=lambda rm: (rm[1].start() - rm[1].end(), rm[1].start()))
    for rule, m in matches:
        consider(_rule_edit(text, rule, m, protected))
    # Dictionary swaps last: a phrase rule that covers the word wins.
    for edit in _synonym_edits(text, mode, level):
        consider(edit)
    for edit in _whitespace_edits(text):
        consider(edit)

    return _capitalize(text, edits, protected), failed


# --- model rewrites ------------------------------------------------------------------

_UNIT = regex.compile(r"\s+|[\p{L}\p{M}\p{N}_'\u2019]+|[^\s\p{L}\p{M}\p{N}_]")


def diff_edits(original: str, rewritten: str, mode: Mode) -> list[Edit]:
    """Express a full rewrite as word-level edits against the original."""
    a = [m.group(0) for m in _UNIT.finditer(original)]
    b = [m.group(0) for m in _UNIT.finditer(rewritten)]
    a_pos = [0]
    for unit in a:
        a_pos.append(a_pos[-1] + len(unit))
    ops = [op for op in SequenceMatcher(None, a, b, autojunk=False).get_opcodes()]

    # Join edits separated only by a single space so a rewritten phrase is one edit.
    merged: list[tuple[int, int, int, int]] = []
    for tag, i1, i2, j1, j2 in ops:
        if tag == "equal":
            continue
        if merged:
            pi1, pi2, pj1, _ = merged[-1]
            gap = a[pi2:i1]
            if len(gap) <= 1 and all(g.isspace() for g in gap):
                merged[-1] = (pi1, i2, pj1, j2)
                continue
        merged.append((i1, i2, j1, j2))

    protected = SpanIndex(protected_spans(original, mode))
    edits: list[Edit] = []
    for i1, i2, j1, j2 in merged:
        start, end = a_pos[i1], a_pos[i2]
        edit = Edit(
            start=start,
            end=end,
            original=original[start:end],
            replacement="".join(b[j1:j2]),
            source="llm",
            category=Category.REWRITE,
            level=None,
            reason="Rewritten by Claude",
        )
        if protected.overlaps(start, end):
            edit.issues.append("Changes text that must stay exactly as written")
        edit.issues.extend(check_edit(original, edit))
        edits.append(edit)
    return edits
