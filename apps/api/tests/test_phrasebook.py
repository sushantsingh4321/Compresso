"""Everyday-phrasing rules: what they shorten, and the meanings they must not touch."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.modules.optimization.engine import apply, propose
from app.modules.optimization.protect import Mode
from app.modules.optimization.rules import Level
from app.modules.tokenization.assets import AssetStore
from app.modules.tokenization.registry import MODELS, TokenizerRegistry
from app.modules.verification.check import Status, compare

T, PR = Mode.TEXT, Mode.PROMPT
C, B, A = Level.CONSERVATIVE, Level.BALANCED, Level.AGGRESSIVE


def optimize(text: str, mode: Mode = T, level: Level = B) -> str:
    edits, _ = propose(text, mode, level)
    # As the app does: suggestions that need review start unapplied.
    return apply(text, [e for e in edits if e.default_accepted])


@pytest.mark.parametrize(
    ("original", "mode", "level", "expected"),
    [
        # Openers and stock email lines.
        (
            "I just wanted to let you know that the build is green.",
            T,
            B,
            "The build is green.",
        ),
        (
            "I am writing this email in order to inform you that we have made the decision "
            "to postpone the launch.",
            T,
            B,
            "We have decided to postpone the launch.",
        ),
        ("Please do not hesitate to reach out to me.", T, B, "Please contact me."),
        ("Please find attached the report.", T, B, "Attached is the report."),
        ("I hope you are doing well. The report is ready.", T, A, "The report is ready."),
        # Wordy verb phrases and simpler words.
        ("I am going to be a little bit late.", T, B, "I will be a bit late."),
        ("We utilized the cache.", T, C, "We used the cache."),
        ("They made use of the API.", T, C, "They used the API."),
        ("Do not ever share passwords.", PR, C, "Never share passwords."),
        ("A number of tests failed.", T, B, "Several tests failed."),
        ("Answer in a concise manner.", PR, B, "Answer concisely."),
        ("The office is located in Pune.", T, B, "The office is in Pune."),
        ("All of the files changed.", T, C, "All the files changed."),
        # Requests to a model.
        (
            "Can you please help me write a function that returns the average?",
            PR,
            B,
            "Write a function that returns the average.",
        ),
        (
            "I would like you to please act as an expert Python developer.",
            PR,
            B,
            "Act as an expert Python developer.",
        ),
        (
            "Please make sure that you handle the empty case.",
            PR,
            B,
            "Handle the empty case.",
        ),
        ("Also, please make sure to add tests.", PR, B, "Add tests."),
        ("It is very important that you cite sources.", PR, B, "Cite sources."),
        (
            "Check the order number first before doing anything else.",
            PR,
            B,
            "Check the order number first.",
        ),
    ],
)
def test_shortens(original: str, mode: Mode, level: Level, expected: str) -> None:
    assert optimize(original, mode, level) == expected


@pytest.mark.parametrize(
    ("text", "mode", "level"),
    [
        # "going to" as movement, not the future.
        ("I am going to the store.", T, A),
        ("She is going to work.", T, A),
        # Words with a second meaning the hedges and intensifiers must not touch.
        ("Use tabs rather than spaces.", PR, A),
        ("What kind of database is it?", T, A),
        ("Explain the error clearly.", PR, A),
        ("Treat every user fairly.", PR, A),
        ("This is not quite right.", T, A),
        ("The loop is deeply nested.", PR, A),
        # A repeated sentence can be a second step.
        ("Back up the database. Deploy. Back up the database.", PR, B),
        # "please make sure" before a clause is an instruction to verify.
        ("Make sure the file exists.", PR, B),
    ],
)
def test_leaves_meaning_alone(text: str, mode: Mode, level: Level) -> None:
    out = optimize(text, mode, level)
    for word in ("rather", "kind", "clearly", "fairly", "quite", "deeply", "store", "work"):
        if word in text:
            assert word in out, out
    if "Back up" in text:
        assert out == text
    if text.startswith("Make sure the file"):
        assert "Make sure the file exists" in out


def test_never_changes_a_negation_into_an_invitation() -> None:
    # "do not hesitate to contact me" is an invitation; "do not contact me" is not.
    text = "Please do not contact me after 6 pm."
    for level in (B, A):
        out = optimize(text, T, level)
        assert "not contact me after 6 pm" in out.lower(), out
        assert compare(text, out).verdict is Status.PASSED


SAMPLES = {
    "casual": (
        T,
        "Hey, I just wanted to let you know that I am going to be a little bit late to the "
        "meeting today because of the fact that my train has been delayed. I will try my best "
        "to get there as soon as possible.",
    ),
    "email": (
        T,
        "I am writing this email in order to inform you that we have made the decision to "
        "postpone the product launch until a later date. Due to the fact that there are a "
        "number of outstanding issues that need to be addressed, we believe that it would be "
        "in the best interest of all parties involved to take some additional time. Please do "
        "not hesitate to reach out to me if you have any questions or concerns regarding this "
        "matter.",
    ),
    "prompt": (
        PR,
        "I would like you to please act as an expert Python developer. Can you please help me "
        "write a function that basically takes a list of numbers and returns the average? "
        "Please make sure that you handle the case where the list is empty. It is very "
        "important that you add comments to the code so that I can understand what is going "
        "on. Also, please make sure to explain your answer in a way that is easy to "
        "understand for a beginner.",
    ),
}


@pytest.mark.parametrize("name", sorted(SAMPLES))
async def test_realistic_samples_save_tokens_and_keep_meaning(name: str) -> None:
    """A regression floor: wordy, realistic text must shrink at Balanced, and the full
    verification must still pass. Measured with the o200k tokenizer (GPT-4o)."""
    mode, text = SAMPLES[name]
    out = optimize(text, mode, B)
    store = AssetStore(Path.home() / ".cache" / "compresso", auto_download=True)
    tokenizer = TokenizerRegistry(store, anthropic_api_key=None).adapter(MODELS["gpt-4o"])
    before = (await tokenizer.tokenize(text)).count
    after = (await tokenizer.tokenize(out)).count
    assert (before - after) / before >= 0.25, (before, after, out)
    assert compare(text, out).verdict is Status.PASSED, out


# --- dictionary synonyms ----------------------------------------------------------


def _synonym_edits(text: str, mode: Mode = T, level: Level = B) -> list[tuple[str, str]]:
    edits, _ = propose(text, mode, level)
    return [(e.original, e.replacement) for e in edits if (e.rule_id or "").startswith("synonym.")]


def test_dictionary_suggests_a_cheaper_synonym_for_review() -> None:
    edits, _ = propose("The crowd caused pandemonium at sunup.", T, B)
    swaps = {e.original: e for e in edits if e.rule_id == "synonym.wordnet"}
    assert swaps["pandemonium"].replacement == "chaos"
    assert swaps["sunup"].replacement == "dawn"
    for e in swaps.values():
        assert e.needs_review and not e.default_accepted


def test_dictionary_keeps_inflection_and_case() -> None:
    assert ("Traversed", "Crossed") in _synonym_edits("Traversed the bridge.")
    assert ("labyrinths", "mazes") in _synonym_edits("They built labyrinths.")


def test_dictionary_skips_names_prompts_and_conservative() -> None:
    assert _synonym_edits("We met Pandemonium Ltd.") == []
    assert _synonym_edits("Describe the pandemonium.", PR) == []
    assert _synonym_edits("It was pandemonium.", T, C) == []


def test_dictionary_entries_are_well_formed() -> None:
    from app.modules.optimization.engine import synonyms

    table = synonyms()
    assert len(table) > 25000
    for form, entry in table.items():
        assert all(w.isalpha() and w.islower() for w in form.split(" ")), form
        assert entry.pos in {"noun", "verb", "adjective", "adverb", "word"}
        assert entry.confidence in {"high", "medium"}
        assert entry.options and all(o.isalpha() for o in entry.options)
        assert "not" not in entry.options and "never" not in entry.options
        # A synonym is never one of the phrase's own words ("dollar sign" -> "dollar").
        assert not set(entry.options) & set(form.split(" ")[1:]), form


def test_dictionary_phrases_and_levels() -> None:
    assert ("for the most part", "largely") in _synonym_edits(
        "Results were, for the most part, positive."
    ) or ("for the most part", "mostly") in _synonym_edits(
        "Results were, for the most part, positive."
    )
    # Broader (any-sense) entries only at Aggressive.
    assert _synonym_edits("Leave at once.", T, B) == []
    assert ("at once", "immediately") in _synonym_edits("Leave at once.", T, A)
    # Two-word verbs have literal meanings WordNet does not list: never swapped.
    assert _synonym_edits("Back up the database. Do it before launch.", T, A) == []
