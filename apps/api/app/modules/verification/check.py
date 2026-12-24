"""Compare the critical information in an original text and a rewrite of it."""

from __future__ import annotations

import enum
from collections import Counter
from dataclasses import dataclass, field

import regex

from app.modules.verification.facts import Fact, FactKind, extract


class Status(enum.StrEnum):
    PASSED = "passed"
    WARNING = "warning"
    FAILED = "failed"


@dataclass(frozen=True)
class CategoryRule:
    label: str
    #: Severity when a value in the original is missing from the rewrite.
    missing: Status
    #: Severity when the rewrite contains a value the original does not.
    added: Status
    #: Severity when a value survives but appears fewer times.
    fewer: Status


CATEGORIES: dict[FactKind, CategoryRule] = {
    FactKind.NEGATION: CategoryRule("Negations", Status.FAILED, Status.FAILED, Status.WARNING),
    FactKind.NUMBER: CategoryRule("Numbers", Status.FAILED, Status.FAILED, Status.WARNING),
    FactKind.QUANTITY: CategoryRule(
        "Quantities and units", Status.FAILED, Status.FAILED, Status.WARNING
    ),
    FactKind.DATE: CategoryRule("Dates and times", Status.FAILED, Status.FAILED, Status.WARNING),
    FactKind.NAME: CategoryRule("Names", Status.FAILED, Status.WARNING, Status.PASSED),
    FactKind.CONDITION: CategoryRule("Conditions", Status.FAILED, Status.WARNING, Status.WARNING),
    FactKind.CONSTRAINT: CategoryRule("Constraints", Status.FAILED, Status.WARNING, Status.WARNING),
    FactKind.QUALIFIER: CategoryRule(
        "Hedges and quantifiers", Status.FAILED, Status.WARNING, Status.PASSED
    ),
    FactKind.FORMAT: CategoryRule("Output formats", Status.FAILED, Status.WARNING, Status.PASSED),
    FactKind.URL: CategoryRule("Links", Status.FAILED, Status.WARNING, Status.PASSED),
    FactKind.EMAIL: CategoryRule("Email addresses", Status.FAILED, Status.WARNING, Status.PASSED),
    FactKind.CODE: CategoryRule("Code", Status.FAILED, Status.WARNING, Status.WARNING),
    FactKind.PLACEHOLDER: CategoryRule(
        "Variables and placeholders", Status.FAILED, Status.WARNING, Status.WARNING
    ),
    FactKind.MARKUP: CategoryRule("Tags and markup", Status.FAILED, Status.WARNING, Status.WARNING),
    FactKind.QUOTE: CategoryRule("Quoted text", Status.FAILED, Status.WARNING, Status.PASSED),
}

#: Categories that change what a text instructs or asserts; used to check each
#: individual edit.
CRITICAL = frozenset(CATEGORIES)

METHOD = "deterministic"
DISCLAIMER = (
    "Pattern-based checks for negations, numbers, dates, names, conditions, constraints, "
    "hedges and quantifiers, "
    "output formats and literal spans. They catch lost or changed facts; they do not prove "
    "that the two texts mean the same thing."
)

_ORDER = {Status.PASSED: 0, Status.WARNING: 1, Status.FAILED: 2}


def worst(statuses: list[Status]) -> Status:
    return max(statuses, key=_ORDER.__getitem__, default=Status.PASSED)


@dataclass
class CategoryResult:
    kind: FactKind
    label: str
    status: Status
    original_count: int
    optimized_count: int
    missing: list[str] = field(default_factory=list)
    added: list[str] = field(default_factory=list)
    fewer: list[str] = field(default_factory=list)


@dataclass
class Verification:
    verdict: Status
    categories: list[CategoryResult]

    @property
    def issues(self) -> list[str]:
        out: list[str] = []
        for c in self.categories:
            if c.missing:
                out.append(f"{c.label}: removed {', '.join(_quote(v) for v in c.missing)}")
            if c.added:
                out.append(f"{c.label}: added {', '.join(_quote(v) for v in c.added)}")
            if c.fewer and c.status is not Status.PASSED:
                out.append(f"{c.label}: fewer {', '.join(_quote(v) for v in c.fewer)}")
        return out


def _quote(value: str) -> str:
    short = value if len(value) <= 40 else value[:37] + "…"
    return f"“{short}”"


def _contains_word(text: str, word: str) -> bool:
    return regex.search(rf"(?<![\w]){regex.escape(word)}(?![\w])", text) is not None


def _values(facts: list[Fact], kind: FactKind) -> Counter[str]:
    return Counter(f.value for f in facts if f.kind is kind)


def compare(original: str, optimized: str, kinds: frozenset[FactKind] = CRITICAL) -> Verification:
    before = extract(original, kinds)
    after = extract(optimized, kinds)
    results: list[CategoryResult] = []
    for kind, rule in CATEGORIES.items():
        if kind not in kinds:
            continue
        a, b = _values(before, kind), _values(after, kind)
        if kind is FactKind.NAME:
            # Whether a word counts as a name depends on where it sits in a sentence, so
            # a name that moved to the start of one is still present: look for the word.
            missing = sorted(v for v in a if not _contains_word(optimized, v))
            added = sorted(v for v in b if not _contains_word(original, v))
        else:
            missing = sorted(v for v in a if v not in b)
            added = sorted(v for v in b if v not in a)
        fewer = sorted(v for v in a if v in b and b[v] < a[v])
        status = worst(
            [
                rule.missing if missing else Status.PASSED,
                rule.added if added else Status.PASSED,
                rule.fewer if fewer else Status.PASSED,
            ]
        )
        results.append(
            CategoryResult(
                kind=kind,
                label=rule.label,
                status=status,
                original_count=sum(a.values()),
                optimized_count=sum(b.values()),
                missing=missing,
                added=added,
                fewer=fewer,
            )
        )
    return Verification(worst([r.status for r in results]), results)


def literal_spans_kept(optimized: str, spans: list[str]) -> list[str]:
    """Protected spans from the original that do not appear verbatim in the rewrite."""
    return [s for s in dict.fromkeys(spans) if s not in optimized]
