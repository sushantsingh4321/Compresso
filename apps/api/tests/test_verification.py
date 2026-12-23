from __future__ import annotations

import pytest

from app.modules.verification.check import Status, compare
from app.modules.verification.facts import FactKind, extract


def values(text: str, kind: FactKind) -> list[str]:
    return [f.value for f in extract(text, frozenset({kind}))]


@pytest.mark.parametrize(
    ("original", "rewrite"),
    [
        ("Do not delete the file.", "Don't delete the file."),
        ("You cannot leave.", "You can't leave."),
        ("We shipped 1,000 units.", "We shipped 1000 units."),
        ("Give me five examples.", "Give me 5 examples."),
        ("In the event that it rains, stay inside.", "If it rains, stay inside."),
        ("You have to reply at all times.", "You must always reply."),
        ("Return the answer as JSON.", "Return JSON."),
        ("See https://example.com/docs.", "Docs: https://example.com/docs"),
        ("Ask Alice and Bob before Friday.", "Before Friday, ask Alice and Bob."),
        ("It takes 5 minutes.", "It takes 5 minutes."),
    ],
)
def test_equivalent_phrasings_pass(original: str, rewrite: str) -> None:
    result = compare(original, rewrite)
    assert result.verdict is Status.PASSED, result.issues


@pytest.mark.parametrize(
    ("original", "rewrite", "kind"),
    [
        ("Do not delete the file.", "Delete the file.", FactKind.NEGATION),
        ("Delete the file.", "Never delete the file.", FactKind.NEGATION),
        ("We shipped 1,000 units.", "We shipped 100 units.", FactKind.NUMBER),
        ("The deadline is 5 March 2026.", "The deadline is 6 March 2026.", FactKind.DATE),
        ("Use at most 3 bullets.", "Use bullets.", FactKind.CONSTRAINT),
        ("You must reply.", "Reply if you like.", FactKind.CONSTRAINT),
        ("Reply unless you are busy.", "Reply.", FactKind.CONDITION),
        ("Return the answer as JSON.", "Return the answer.", FactKind.FORMAT),
        ("Email ops@example.com today.", "Email ops today.", FactKind.EMAIL),
        ("Replace {name} with the user.", "Replace the name with the user.", FactKind.PLACEHOLDER),
        ("Run `make test` first.", "Run the tests first.", FactKind.CODE),
        ("Wrap it in <answer> tags.", "Wrap it in tags.", FactKind.MARKUP),
        ("Ask Alice and Bob.", "Ask Alice.", FactKind.NAME),
        ('Reply with "Approved".', "Reply with approval.", FactKind.QUOTE),
    ],
)
def test_lost_or_changed_facts_fail(original: str, rewrite: str, kind: FactKind) -> None:
    result = compare(original, rewrite)
    assert result.verdict is Status.FAILED
    failed = {c.kind for c in result.categories if c.status is Status.FAILED}
    assert kind in failed, result.issues


def test_fewer_negations_is_a_warning() -> None:
    result = compare("Do not run. Do not walk.", "Do not run or walk.")
    neg = next(c for c in result.categories if c.kind is FactKind.NEGATION)
    assert neg.status is Status.WARNING
    assert neg.fewer == ["not"]
    assert result.verdict is Status.WARNING


def test_number_values_are_normalized() -> None:
    assert values("1,000 and 1000.0 and twenty-five", FactKind.NUMBER) == ["1000", "1000", "25"]


def test_sentence_initial_words_are_not_names() -> None:
    assert values("Yesterday we met. The report is done.", FactKind.NAME) == []
    assert values("We met Alice. Alice agreed.", FactKind.NAME) == ["Alice", "Alice"]


def test_issues_are_readable() -> None:
    result = compare("Do not delete 5 files.", "Delete files.")
    assert "Negations: removed “not”" in result.issues
    assert "Numbers: removed “5”" in result.issues
