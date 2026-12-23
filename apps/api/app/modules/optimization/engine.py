"""Turn a text into a list of independent, non-overlapping edits.

Edits are expressed against the original text so a person can accept or reject each
one. Every edit is checked on its own: the sentence around it must keep the same
negations, numbers, dates, conditions, constraints and literal spans, or it is dropped
(rule edits) or flagged (model rewrites).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from difflib import SequenceMatcher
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

    @property
    def safe(self) -> bool:
        return not self.issues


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
        # Deleting the first words of a sentence: capitalize the word that now starts it.
        if (
            at_sentence_start(text, start)
            and end < n
            and text[end].islower()
            and not protected.contains(end)
        ):
            replacement = text[end].upper()
            end += 1
    else:
        replacement = match_case(m.group(0), m.expand(rule.replacement))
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
    )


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
        key = regex.sub(r"\s+", " ", sentence.lower())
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


def propose(text: str, mode: Mode, level: Level) -> tuple[list[Edit], int]:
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
        # identical sentence earlier in the text still states them.
        for edit in _duplicate_sentence_edits(text):
            consider(edit, check=False)
    for rule in rules_for(mode, level):
        for m in rule.pattern.finditer(text):
            consider(_rule_edit(text, rule, m, protected))
    for edit in _whitespace_edits(text):
        consider(edit)

    edits.sort(key=lambda e: e.start)
    return edits, failed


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
