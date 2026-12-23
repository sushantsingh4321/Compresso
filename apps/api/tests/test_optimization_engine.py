from __future__ import annotations

import pytest

from app.modules.optimization.engine import apply, diff_edits, propose
from app.modules.optimization.protect import Mode
from app.modules.optimization.rules import RULES, Level, rules_for
from app.modules.verification.check import Status, compare


def optimize(text: str, mode: Mode = Mode.TEXT, level: Level = Level.BALANCED) -> str:
    edits, _ = propose(text, mode, level)
    # As the app does: suggestions that need review start unapplied.
    return apply(text, [e for e in edits if e.default_accepted])


@pytest.mark.parametrize(
    ("original", "expected"),
    [
        ("We met in order to plan.", "We met to plan."),
        ("In order to plan, we met.", "To plan, we met."),
        ("IN ORDER TO PLAN", "TO PLAN"),
        ("Due to the fact that it rained, we left.", "Because it rained, we left."),
        ("At this point in time we wait.", "Now we wait."),
        ("In the event that it fails, retry.", "If it fails, retry."),
        ("A large number of users left.", "Many users left."),
        ("Do it prior to launch.", "Do it before launch."),
        ("She is able to help.", "She can help."),
        ("Each and every test passed.", "Every test passed."),
        ("The end result was good.", "The result was good."),
        ("They joined together.", "They joined."),
        ("We completely eliminated it.", "We eliminated it."),
        ("We will make a decision soon.", "We will decide soon."),
        ("She made a decision.", "She decided."),
        ("It is important to note that sales grew.", "Sales grew."),
        ("We are in the process of reviewing it.", "We are reviewing it."),
        ("Basically, it works.", "It works."),
        ("It works, basically, as planned.", "It works as planned."),
        ("We back up on a daily basis.", "We back up daily."),
        ("Two  spaces.", "Two spaces."),
        ("Line one.   \nLine two.", "Line one.\nLine two."),
        ("One.\n\n\n\nTwo.", "One.\n\nTwo."),
    ],
)
def test_rules(original: str, expected: str) -> None:
    assert optimize(original) == expected


def test_levels_are_cumulative() -> None:
    conservative = {r.id for r in rules_for(Mode.TEXT, Level.CONSERVATIVE)}
    balanced = {r.id for r in rules_for(Mode.TEXT, Level.BALANCED)}
    aggressive = {r.id for r in rules_for(Mode.TEXT, Level.AGGRESSIVE)}
    assert conservative < balanced < aggressive
    # Balanced rules do not run at Conservative.
    assert (
        optimize("We will make a decision.", level=Level.CONSERVATIVE) == "We will make a decision."
    )


def test_rule_ids_and_reasons() -> None:
    assert len({r.id for r in RULES}) == len(RULES)
    assert all(r.reason for r in RULES)


def test_intensifiers_only_at_aggressive_and_never_after_negation() -> None:
    text = "This is very good. This is not very good."
    assert optimize(text, level=Level.BALANCED) == text
    assert optimize(text, level=Level.AGGRESSIVE) == "This is good. This is not very good."


def test_duplicate_sentences_only_at_aggressive() -> None:
    text = "Back up the database first. Then deploy. Back up the database first."
    assert optimize(text, level=Level.BALANCED) == text
    assert optimize(text, level=Level.AGGRESSIVE) == "Back up the database first. Then deploy."


@pytest.mark.parametrize(
    "text",
    [
        'The phrase "in order to" is wordy.',
        "Run `in order to` as a test string.",
        "See https://example.com/in-order-to for details.",
    ],
)
def test_protected_spans_are_untouched(text: str) -> None:
    assert optimize(text) == text


def test_prompt_mode_keeps_code_examples_and_variables() -> None:
    prompt = (
        "Please summarize {document} in order to help the reader.\n"
        "```python\n# in order to   keep  this\nprint('a large number of')\n```\n"
        "<example>\nIn order to start, basically, press go.\n</example>\n"
        "I would like you to reply in JSON."
    )
    out = optimize(prompt, Mode.PROMPT)
    assert out == (
        "Summarize {document} to help the reader.\n"
        "```python\n# in order to   keep  this\nprint('a large number of')\n```\n"
        "<example>\nIn order to start, basically, press go.\n</example>\n"
        "Reply in JSON."
    )


def test_politeness_rules_are_prompt_only() -> None:
    assert optimize("Please reply.", Mode.TEXT) == "Please reply."
    assert optimize("Please reply.", Mode.PROMPT) == "Reply."


def test_rule_output_keeps_critical_information() -> None:
    text = (
        "In the event that the build fails, do not deploy. Due to the fact that we have "
        "5 servers, each and every one must be checked prior to 3 March 2026. "
        "It is important to note that Alice is able to approve it at all times."
    )
    for level in Level:
        result = compare(text, optimize(text, level=level))
        assert result.verdict is Status.PASSED, (level, result.issues)


@pytest.mark.parametrize(
    ("original", "rewritten"),
    [
        ("In order to plan, we met on Monday.", "To plan, we met Monday."),
        ("Hello world", "Hello world"),
        ("Alpha beta gamma.\n\nDelta.", "Alpha gamma.\nDelta epsilon."),
        ("👋 Hi there, friend.", "👋 Hi, friend!"),
        ("", "New text."),
    ],
)
def test_diff_edits_reproduce_the_rewrite(original: str, rewritten: str) -> None:
    edits = diff_edits(original, rewritten, Mode.TEXT)
    assert apply(original, edits) == rewritten
    assert all(original[e.start : e.end] == e.original for e in edits)


def test_diff_edits_flag_changed_facts() -> None:
    edits = diff_edits("Do not deploy 5 servers.", "Deploy 6 servers.", Mode.TEXT)
    assert edits and all(not e.safe for e in edits)
    issues = " ".join(i for e in edits for i in e.issues)
    assert "Negations" in issues
    assert "Changes text that must stay exactly as written" in issues
