"""Score the deterministic meaning check against a hand-labelled set of rewrites.

Each case is an original, a rewrite and a label: "same" (meaning kept) or "changed".
The check *catches* a changed case when its verdict is not "passed", and raises a *false
alarm* when it flags a "same" case. The labels were written by the developers; they
measure what the check can and cannot see, not how often users meet each kind of change.
"""

from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

from app.modules.verification.check import Status, compare

CASES_PATH = Path(__file__).parent / "data" / "meaning_cases.json"


@dataclass(frozen=True)
class CaseResult:
    id: str
    original: str
    rewrite: str
    label: str
    change: str | None
    verdict: Status
    issues: list[str]

    @property
    def flagged(self) -> bool:
        return self.verdict is not Status.PASSED

    @property
    def correct(self) -> bool:
        return self.flagged == (self.label == "changed")


@dataclass(frozen=True)
class EvalReport:
    results: list[CaseResult]
    by_change: dict[str, tuple[int, int]] = field(default_factory=dict)

    @property
    def changed(self) -> list[CaseResult]:
        return [r for r in self.results if r.label == "changed"]

    @property
    def same(self) -> list[CaseResult]:
        return [r for r in self.results if r.label == "same"]

    @property
    def caught(self) -> int:
        return sum(r.flagged for r in self.changed)

    @property
    def false_alarms(self) -> int:
        return sum(r.flagged for r in self.same)


@cache
def evaluate() -> EvalReport:
    data = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    results: list[CaseResult] = []
    by_change: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for case in data["cases"]:
        v = compare(case["original"], case["rewrite"])
        r = CaseResult(
            id=case["id"],
            original=case["original"],
            rewrite=case["rewrite"],
            label=case["label"],
            change=case["change"],
            verdict=v.verdict,
            issues=v.issues,
        )
        results.append(r)
        if r.label == "changed" and r.change:
            by_change[r.change][1] += 1
            by_change[r.change][0] += int(r.flagged)
    return EvalReport(results, {k: (v[0], v[1]) for k, v in sorted(by_change.items())})
