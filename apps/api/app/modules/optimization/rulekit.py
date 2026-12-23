"""Building blocks for optimization rules: levels, categories and rule constructors."""

from __future__ import annotations

import enum
from dataclasses import dataclass

import regex

from app.modules.optimization.protect import Mode


class Level(enum.StrEnum):
    CONSERVATIVE = "conservative"
    BALANCED = "balanced"
    AGGRESSIVE = "aggressive"

    @property
    def rank(self) -> int:
        return {"conservative": 0, "balanced": 1, "aggressive": 2}[self.value]


class Category(enum.StrEnum):
    WORDY_PHRASE = "wordy_phrase"
    REDUNDANCY = "redundancy"
    NOMINALIZATION = "nominalization"
    FILLER = "filler"
    INTENSIFIER = "intensifier"
    POLITENESS = "politeness"
    WHITESPACE = "whitespace"
    DUPLICATE = "duplicate_sentence"
    REWRITE = "rewrite"
    SIMPLER_WORD = "simpler_word"
    OPENER = "opener"
    REQUEST = "request"
    SYNONYM = "synonym"


CATEGORY_LABELS: dict[Category, str] = {
    Category.WORDY_PHRASE: "Wordy phrase",
    Category.REDUNDANCY: "Redundancy",
    Category.NOMINALIZATION: "Noun phrase to verb",
    Category.FILLER: "Filler",
    Category.INTENSIFIER: "Intensifier",
    Category.POLITENESS: "Politeness",
    Category.WHITESPACE: "Whitespace",
    Category.DUPLICATE: "Repeated sentence",
    Category.REWRITE: "Rewrite",
    Category.SIMPLER_WORD: "Simpler word",
    Category.OPENER: "Throat-clearing",
    Category.REQUEST: "Request to instruction",
    Category.SYNONYM: "Dictionary synonym",
}

BOTH = frozenset({Mode.TEXT, Mode.PROMPT})
TEXT = frozenset({Mode.TEXT})
PROMPT = frozenset({Mode.PROMPT})


@dataclass(frozen=True)
class Rule:
    id: str
    pattern: regex.Pattern[str]
    #: Replacement template (``\\1`` back-references allowed). Empty means delete.
    replacement: str
    level: Level
    category: Category
    reason: str
    modes: frozenset[Mode] = BOTH

    @property
    def deletes(self) -> bool:
        return self.replacement == ""


_GAP = r"(?:[ \t]+|[ \t]*\n[ \t]*)"
_LEFT = r"(?<![\w'\u2019\-])"
_RIGHT = r"(?![\w'\u2019\-])"
_SENTENCE_START = r"(?:(?<=^)|(?<=[.!?][ \t]+)|(?<=\n[ \t]*)|(?<=^[ \t]*(?:[-*+•]|\d+[.)])[ \t]+))"


def _alt(phrases: list[str]) -> str:
    parts = sorted(phrases, key=len, reverse=True)
    return "|".join(regex.escape(p, literal_spaces=True).replace(" ", _GAP) for p in parts)


def phrase(
    rule_id: str,
    phrases: str | list[str],
    replacement: str,
    level: Level,
    category: Category,
    reason: str,
    modes: frozenset[Mode] = BOTH,
) -> Rule:
    items = [phrases] if isinstance(phrases, str) else phrases
    pattern = regex.compile(rf"{_LEFT}(?:{_alt(items)}){_RIGHT}", regex.I)
    return Rule(rule_id, pattern, replacement, level, category, reason, modes)


def pattern(
    rule_id: str,
    source: str,
    replacement: str,
    level: Level,
    category: Category,
    reason: str,
    modes: frozenset[Mode] = BOTH,
) -> Rule:
    compiled = regex.compile(rf"{_LEFT}(?:{source.replace(' ', _GAP)}){_RIGHT}", regex.I)
    return Rule(rule_id, compiled, replacement, level, category, reason, modes)


def drop(
    rule_id: str,
    phrases: str | list[str],
    level: Level,
    category: Category,
    reason: str,
    modes: frozenset[Mode] = BOTH,
) -> Rule:
    """Delete a phrase together with a trailing comma and the space after it."""
    items = [phrases] if isinstance(phrases, str) else phrases
    compiled = regex.compile(rf"{_LEFT}(?:{_alt(items)}),?[ \t]+(?=\S)", regex.I)
    return Rule(rule_id, compiled, "", level, category, reason, modes)


def inflected(
    rule_id: str,
    pairs: list[tuple[str, str]],
    level: Level,
    category: Category,
    reason: str,
    modes: frozenset[Mode] = BOTH,
) -> list[Rule]:
    """One rule per verb form: ("make a decision", "decide"), ("made a decision", "decided")."""
    return [
        phrase(f"{rule_id}.{i}", src, dst, level, category, reason, modes)
        for i, (src, dst) in enumerate(pairs)
    ]


C, B, A = Level.CONSERVATIVE, Level.BALANCED, Level.AGGRESSIVE
W, R, N = Category.WORDY_PHRASE, Category.REDUNDANCY, Category.NOMINALIZATION
F, X, P = Category.FILLER, Category.INTENSIFIER, Category.POLITENESS


def _verb(base: str, third: str, past: str, ing: str) -> tuple[str, str, str, str]:
    return base, third, past, ing


def _nominal(
    rule_id: str,
    verb_forms: tuple[str, str, str, str],
    tail: str,
    target: tuple[str, str, str, str],
) -> list[Rule]:
    pairs = [(f"{v} {tail}", t) for v, t in zip(verb_forms, target, strict=True)]
    return inflected(
        rule_id, pairs, B, N, f"“{verb_forms[0]} {tail}” says “{target[0]}” in more words"
    )


MAKE = _verb("make", "makes", "made", "making")
GIVE = _verb("give", "gives", "gave", "giving")
TAKE = _verb("take", "takes", "took", "taking")
CONDUCT = _verb("conduct", "conducts", "conducted", "conducting")
PERFORM = _verb("perform", "performs", "performed", "performing")
PROVIDE = _verb("provide", "provides", "provided", "providing")
COME = _verb("come", "comes", "came", "coming")
REACH = _verb("reach", "reaches", "reached", "reaching")
HAVE = _verb("have", "has", "had", "having")
