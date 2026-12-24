"""Print how the meaning check scores on the labelled set.

uv run python -m scripts.eval_meaning
"""

from __future__ import annotations

from app.modules.verification.evaluation import evaluate


def main() -> int:
    report = evaluate()
    changed, same = len(report.changed), len(report.same)
    print(f"Meaning changed: caught {report.caught} of {changed}")
    print(f"Meaning kept:    flagged {report.false_alarms} of {same} (false alarms)")
    print()
    for change, (caught, total) in report.by_change.items():
        print(f"  {change:<20} {caught}/{total}")
    print()
    for r in report.results:
        if not r.correct:
            kind = "missed" if r.label == "changed" else "false alarm"
            detail = "; ".join(r.issues) or "no issue found"
            print(f"{r.id} {kind}: {r.original!r} -> {r.rewrite!r} ({detail})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
