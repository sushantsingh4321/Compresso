"""Spans the optimizer must leave exactly as written.

Text mode protects literal facts: numbers, quantities, dates, links, email addresses,
code, placeholders, markup and quotations. Prompt mode also protects whole structural
blocks a model reads literally: fenced and indented code, JSON/YAML-looking blocks,
example and schema sections, and template variables.
"""

from __future__ import annotations

import bisect
import enum
from dataclasses import dataclass

import regex

from app.modules.verification.facts import FactKind, extract


class Mode(enum.StrEnum):
    TEXT = "text"
    PROMPT = "prompt"


@dataclass(frozen=True, slots=True)
class Span:
    start: int
    end: int
    reason: str


LITERAL_KINDS = frozenset(
    {
        FactKind.NUMBER,
        FactKind.QUANTITY,
        FactKind.DATE,
        FactKind.URL,
        FactKind.EMAIL,
        FactKind.CODE,
        FactKind.PLACEHOLDER,
        FactKind.MARKUP,
        FactKind.QUOTE,
    }
)

_REASONS = {
    FactKind.NUMBER: "number",
    FactKind.QUANTITY: "quantity",
    FactKind.DATE: "date",
    FactKind.URL: "link",
    FactKind.EMAIL: "email address",
    FactKind.CODE: "code",
    FactKind.PLACEHOLDER: "placeholder",
    FactKind.MARKUP: "markup",
    FactKind.QUOTE: "quotation",
}

_SECTION_TAGS = (
    "example|examples|sample|samples|input|output|format|output_format|schema|template"
    "|context|document|documents|data|code|json|xml|response_format"
)
_SECTION = regex.compile(
    rf"<(?P<tag>{_SECTION_TAGS})(?:\s[^<>]*)?>.*?</(?P=tag)\s*>", regex.I | regex.S
)
_INDENTED_CODE = regex.compile(r"(?:^(?: {4}|\t)[^\n]*\n?)+", regex.M)
_JSONISH_LINE = regex.compile(r'^\s*(?:[{}\[\]]|"[^"\n]*"\s*:|[\w-]+:\s|-\s+[\w-]+:\s)', regex.M)
_EXAMPLE_HEADING = regex.compile(
    r"^(?:#{1,6}\s*)?"
    r"(?:examples?|sample (?:input|output)|output format|expected output|schema)\s*:?\s*$",
    regex.I | regex.M,
)


def _structured_blocks(text: str) -> list[Span]:
    """Runs of three or more lines that look like JSON or YAML."""
    spans: list[Span] = []
    lines = text.splitlines(keepends=True)
    pos = 0
    run_start: int | None = None
    run_len = 0
    for line in [*lines, ""]:
        if line and _JSONISH_LINE.match(line):
            if run_start is None:
                run_start = pos
            run_len += 1
        else:
            if run_start is not None and run_len >= 3:
                spans.append(Span(run_start, pos, "structured data"))
            run_start, run_len = None, 0
        pos += len(line)
    return spans


def _example_sections(text: str) -> list[Span]:
    """A heading such as "Example:" protects itself and the paragraph that follows it."""
    spans: list[Span] = []
    for m in _EXAMPLE_HEADING.finditer(text):
        lead = regex.match(r"\s*", text[m.end() :])
        content_start = m.end() + (lead.end() if lead else 0)
        gap = regex.search(r"\n[ \t]*\n", text[content_start:])
        stop = content_start + gap.start() if gap else len(text)
        spans.append(Span(m.start(), stop, "example"))
    return spans


def protected_spans(text: str, mode: Mode) -> list[Span]:
    spans = [Span(f.start, f.end, _REASONS[f.kind]) for f in extract(text, LITERAL_KINDS)]
    if mode is Mode.PROMPT:
        spans += [Span(m.start(), m.end(), "tagged section") for m in _SECTION.finditer(text)]
        spans += [Span(m.start(), m.end(), "code") for m in _INDENTED_CODE.finditer(text)]
        spans += _structured_blocks(text)
        spans += _example_sections(text)
    return merge(spans)


def merge(spans: list[Span]) -> list[Span]:
    out: list[Span] = []
    for s in sorted(spans, key=lambda s: (s.start, -s.end)):
        if s.end <= s.start:
            continue
        if out and s.start < out[-1].end:
            last = out[-1]
            if s.end > last.end:
                out[-1] = Span(last.start, s.end, last.reason)
            continue
        out.append(s)
    return out


class SpanIndex:
    """Fast overlap queries against sorted, non-overlapping spans."""

    def __init__(self, spans: list[Span]) -> None:
        self.spans = spans
        self._starts = [s.start for s in spans]

    def overlaps(self, start: int, end: int) -> bool:
        i = bisect.bisect_right(self._starts, start) - 1
        for j in (i, i + 1):
            if 0 <= j < len(self.spans):
                s = self.spans[j]
                if s.start < end and start < s.end:
                    return True
        return False

    def contains(self, pos: int) -> bool:
        return self.overlaps(pos, pos + 1)
