"""The rule library: curated, meaning-preserving substitutions.

Rules are phrase-level and deterministic. Every rule states its level, its category and
a reason a person can read. A rule never touches negations, numbers, names, conditions
or constraints (except to replace a wordy condition with its plain equivalent, such as
"in the event that" -> "if"); the engine also re-checks every individual edit and drops
any that changes the critical information around it.

Levels are cumulative: Balanced includes every Conservative rule, Aggressive includes
every Balanced rule.
"""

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

RULES: list[Rule] = [
    # --- Conservative: wordy phrases with an exact plain equivalent --------------------
    phrase("wordy.in_order_to", "in order to", "to", C, W, "“in order to” means “to”"),
    phrase("wordy.so_as_to", "so as to", "to", C, W, "“so as to” means “to”"),
    phrase("wordy.in_an_effort_to", "in an effort to", "to", C, W, "“in an effort to” means “to”"),
    phrase(
        "wordy.because",
        [
            "due to the fact that",
            "owing to the fact that",
            "on account of the fact that",
            "in light of the fact that",
            "in view of the fact that",
            "given the fact that",
            "because of the fact that",
        ],
        "because",
        C,
        W,
        "a five-word way of saying “because”",
    ),
    phrase(
        "wordy.although",
        ["despite the fact that", "in spite of the fact that", "regardless of the fact that"],
        "although",
        C,
        W,
        "a five-word way of saying “although”",
    ),
    phrase("wordy.in_spite_of", "in spite of", "despite", C, W, "“in spite of” means “despite”"),
    phrase(
        "wordy.now",
        [
            "at this point in time",
            "at the present time",
            "at this moment in time",
            "at the current time",
            "at present",
        ],
        "now",
        C,
        W,
        "a long way of saying “now”",
    ),
    phrase("wordy.if", "in the event that", "if", C, W, "“in the event that” means “if”"),
    phrase(
        "wordy.for_the_purpose_of",
        "for the purpose of",
        "for",
        C,
        W,
        "“for the purpose of” means “for”",
    ),
    phrase(
        "wordy.soon",
        ["in the near future", "in the not too distant future", "in the not-too-distant future"],
        "soon",
        C,
        W,
        "a long way of saying “soon”",
    ),
    phrase(
        "wordy.later",
        ["at a later date", "at a later time"],
        "later",
        C,
        W,
        "a long way of saying “later”",
    ),
    phrase(
        "wordy.many",
        ["a large number of", "a great number of", "a great many", "a large quantity of"],
        "many",
        C,
        W,
        "a long way of saying “many”",
    ),
    phrase(
        "wordy.most",
        ["the vast majority of", "the majority of", "a majority of"],
        "most",
        C,
        W,
        "“the majority of” means “most”",
    ),
    phrase("wordy.a_few", "a small number of", "a few", C, W, "“a small number of” means “a few”"),
    phrase("wordy.before", "prior to", "before", C, W, "“prior to” means “before”"),
    phrase("wordy.after", "subsequent to", "after", C, W, "“subsequent to” means “after”"),
    phrase(
        "wordy.near",
        ["in close proximity to", "in the vicinity of"],
        "near",
        C,
        W,
        "a long way of saying “near”",
    ),
    phrase(
        "wordy.about",
        ["with regard to", "with regards to", "in regard to", "in regards to", "in reference to"],
        "about",
        C,
        W,
        "“with regard to” means “about”",
    ),
    phrase(
        "wordy.can",
        ["is able to", "are able to", "am able to"],
        "can",
        C,
        W,
        "“is able to” means “can”",
    ),
    phrase(
        "wordy.could", ["was able to", "were able to"], "could", C, W, "“was able to” means “could”"
    ),
    phrase(
        "wordy.can_ability",
        [
            "has the ability to",
            "have the ability to",
            "has the capacity to",
            "have the capacity to",
        ],
        "can",
        C,
        W,
        "“has the ability to” means “can”",
    ),
    phrase(
        "wordy.until",
        ["until such time as", "until such time that"],
        "until",
        C,
        W,
        "“until such time as” means “until”",
    ),
    phrase("wordy.by_means_of", "by means of", "by", C, W, "“by means of” means “by”"),
    phrase(
        "wordy.except",
        "with the exception of",
        "except",
        C,
        W,
        "“with the exception of” means “except”",
    ),
    phrase("wordy.daily", "on a daily basis", "daily", C, W, "“on a daily basis” means “daily”"),
    phrase(
        "wordy.weekly", "on a weekly basis", "weekly", C, W, "“on a weekly basis” means “weekly”"
    ),
    phrase(
        "wordy.monthly",
        "on a monthly basis",
        "monthly",
        C,
        W,
        "“on a monthly basis” means “monthly”",
    ),
    phrase(
        "wordy.yearly",
        ["on a yearly basis", "on an annual basis"],
        "yearly",
        C,
        W,
        "“on a yearly basis” means “yearly”",
    ),
    phrase(
        "wordy.regularly",
        "on a regular basis",
        "regularly",
        C,
        W,
        "“on a regular basis” means “regularly”",
    ),
    phrase("wordy.always", "at all times", "always", C, W, "“at all times” means “always”"),
    phrase(
        "wordy.without", "in the absence of", "without", C, W, "“in the absence of” means “without”"
    ),
    phrase("wordy.whether", "as to whether", "whether", C, W, "“as to whether” means “whether”"),
    # --- Conservative: redundant pairs -----------------------------------------------
    phrase("redundant.every", "each and every", "every", C, R, "“each and every” repeats itself"),
    phrase(
        "redundant.first",
        "first and foremost",
        "first",
        C,
        R,
        "“first and foremost” repeats itself",
    ),
    phrase("redundant.all", "any and all", "all", C, R, "“any and all” repeats itself"),
    phrase("redundant.void", "null and void", "void", C, R, "“null and void” repeats itself"),
    phrase(
        "redundant.fundamentals",
        "basic fundamentals",
        "fundamentals",
        C,
        R,
        "fundamentals are basic",
    ),
    phrase("redundant.result", "end result", "result", C, R, "a result is the end"),
    phrase("redundant.outcome", "final outcome", "outcome", C, R, "an outcome is final"),
    phrase("redundant.history", "past history", "history", C, R, "history is past"),
    phrase("redundant.plans", "future plans", "plans", C, R, "plans are about the future"),
    phrase(
        "redundant.planning", "advance planning", "planning", C, R, "planning happens in advance"
    ),
    phrase("redundant.warning", "advance warning", "warning", C, R, "a warning comes in advance"),
    phrase("redundant.gift", "free gift", "gift", C, R, "a gift is free"),
    phrase("redundant.bonus", "added bonus", "bonus", C, R, "a bonus is added"),
    phrase(
        "redundant.surprise", "unexpected surprise", "surprise", C, R, "a surprise is unexpected"
    ),
    phrase("redundant.unique", "very unique", "unique", C, R, "“unique” has no degrees"),
    phrase("redundant.facts", "true facts", "facts", C, R, "facts are true"),
    phrase(
        "redundant.consensus",
        "consensus of opinion",
        "consensus",
        C,
        R,
        "a consensus is of opinion",
    ),
    phrase(
        "redundant.essential", "absolutely essential", "essential", C, R, "“essential” is absolute"
    ),
    phrase(
        "redundant.necessary", "absolutely necessary", "necessary", C, R, "“necessary” is absolute"
    ),
    phrase(
        "redundant.remains", "still remains", "remains", C, R, "“remains” already means “still”"
    ),
    pattern(
        "redundant.together",
        r"(join(?:s|ed|ing)?|merg(?:e|es|ed|ing)|combin(?:e|es|ed|ing)"
        r"|collaborat(?:e|es|ed|ing)|cooperat(?:e|es|ed|ing)|gather(?:s|ed|ing)?) together",
        r"\1",
        C,
        R,
        "the verb already means “together”",
    ),
    pattern(
        "redundant.eliminate",
        r"(?:completely|totally|entirely) (eliminat(?:e|es|ed|ing))",
        r"\1",
        C,
        R,
        "“eliminate” is already complete",
    ),
    pattern(
        "redundant.repeat_again",
        r"(repeat(?:s|ed|ing)?) again",
        r"\1",
        C,
        R,
        "“repeat” already means “again”",
    ),
    pattern(
        "redundant.revert_back",
        r"(revert(?:s|ed|ing)?) back",
        r"\1",
        C,
        R,
        "“revert” already means “back”",
    ),
    pattern(
        "redundant.return_back",
        r"(return(?:s|ed|ing)?) back",
        r"\1",
        C,
        R,
        "“return” already means “back”",
    ),
    # --- Balanced: noun phrases that hide a verb -------------------------------------
    *_nominal("nominal.decide", MAKE, "a decision", ("decide", "decides", "decided", "deciding")),
    *_nominal(
        "nominal.assume", MAKE, "an assumption", ("assume", "assumes", "assumed", "assuming")
    ),
    *_nominal(
        "nominal.recommend",
        MAKE,
        "a recommendation",
        ("recommend", "recommends", "recommended", "recommending"),
    ),
    *_nominal(
        "nominal.try", MAKE, "an attempt to", ("try to", "tries to", "tried to", "trying to")
    ),
    *_nominal("nominal.change", MAKE, "a change to", ("change", "changes", "changed", "changing")),
    *_nominal(
        "nominal.consider",
        GIVE,
        "consideration to",
        ("consider", "considers", "considered", "considering"),
    ),
    *_nominal(
        "nominal.consider2",
        TAKE,
        "into consideration",
        ("consider", "considers", "considered", "considering"),
    ),
    *_nominal(
        "nominal.investigate",
        CONDUCT,
        "an investigation into",
        ("investigate", "investigates", "investigated", "investigating"),
    ),
    *_nominal(
        "nominal.investigate2",
        CONDUCT,
        "an investigation of",
        ("investigate", "investigates", "investigated", "investigating"),
    ),
    *_nominal(
        "nominal.analyze",
        PERFORM,
        "an analysis of",
        ("analyze", "analyzes", "analyzed", "analyzing"),
    ),
    *_nominal(
        "nominal.analyze2",
        CONDUCT,
        "an analysis of",
        ("analyze", "analyzes", "analyzed", "analyzing"),
    ),
    *_nominal("nominal.help", PROVIDE, "assistance to", ("help", "helps", "helped", "helping")),
    *_nominal(
        "nominal.conclude",
        COME,
        "to a conclusion",
        ("conclude", "concludes", "concluded", "concluding"),
    ),
    *_nominal("nominal.agree", REACH, "an agreement", ("agree", "agrees", "agreed", "agreeing")),
    *_nominal(
        "nominal.discuss",
        HAVE,
        "a discussion about",
        ("discuss", "discusses", "discussed", "discussing"),
    ),
    phrase(
        "nominal.depends",
        "is dependent on",
        "depends on",
        B,
        N,
        "“is dependent on” means “depends on”",
    ),
    phrase(
        "nominal.depend",
        "are dependent on",
        "depend on",
        B,
        N,
        "“are dependent on” means “depend on”",
    ),
    phrase(
        "nominal.indicates",
        "is indicative of",
        "indicates",
        B,
        N,
        "“is indicative of” means “indicates”",
    ),
    phrase("nominal.needs", "is in need of", "needs", B, N, "“is in need of” means “needs”"),
    # --- Balanced: wordy phrases with a near-exact equivalent ------------------------
    phrase(
        "wordy.effectively",
        "for all intents and purposes",
        "effectively",
        B,
        W,
        "a long way of saying “effectively”",
    ),
    phrase(
        "wordy.ultimately", "at the end of the day", "ultimately", B, W, "an idiom for “ultimately”"
    ),
    phrase(
        "wordy.today",
        ["in this day and age", "in today's world", "in today\u2019s world"],
        "today",
        B,
        W,
        "a long way of saying “today”",
    ),
    phrase(
        "wordy.promptly",
        "in a timely manner",
        "promptly",
        B,
        W,
        "“in a timely manner” means “promptly”",
    ),
    phrase(
        "wordy.in_fact",
        "as a matter of fact",
        "in fact",
        B,
        W,
        "“as a matter of fact” means “in fact”",
    ),
    phrase(
        "wordy.more_than", "in excess of", "more than", B, W, "“in excess of” means “more than”"
    ),
    phrase("wordy.and_as_well_as", "as well as", "and", B, W, "“as well as” usually means “and”"),
    phrase(
        "wordy.whether_or_not",
        "whether or not",
        "whether",
        B,
        W,
        "“whether” already covers “or not”",
    ),
    phrase("wordy.reason", "the reason why", "the reason", B, W, "“why” repeats “the reason”"),
    drop(
        "wordy.process", "in the process of", B, W, "“in the process of” adds nothing to the verb"
    ),
    drop("wordy.a_total_of", "a total of", B, W, "“a total of” adds nothing before a number"),
    # --- Balanced: framing phrases and fillers ---------------------------------------
    drop(
        "filler.framing",
        [
            "it is important to note that",
            "it's important to note that",
            "it is worth noting that",
            "it's worth noting that",
            "it should be noted that",
            "it must be noted that",
            "it is interesting to note that",
            "please note that",
            "needless to say",
        ],
        B,
        F,
        "a framing phrase that adds no information",
    ),
    Rule(
        "filler.comma_wrapped",
        regex.compile(
            r",[ \t]*(?:basically|actually|essentially|honestly|frankly),(?=[ \t])", regex.I
        ),
        "",
        B,
        F,
        "a filler word that adds no information",
    ),
    Rule(
        "filler.sentence_initial",
        regex.compile(
            rf"{_SENTENCE_START}(?:basically|actually|honestly|frankly|essentially),[ \t]+(?=\S)",
            regex.I | regex.M,
        ),
        "",
        B,
        F,
        "an opening filler word that adds no information",
    ),
    drop("filler.basically", "basically", B, F, "a filler word that adds no information"),
    drop("politeness.please", "please", B, P, "politeness does not change the instruction", PROMPT),
    drop("politeness.kindly", "kindly", B, P, "politeness does not change the instruction", PROMPT),
    drop(
        "politeness.request_framing",
        [
            "i would like you to",
            "i'd like you to",
            "i\u2019d like you to",
            "i want you to",
            "i need you to",
            "your task is to",
            "your job is to",
            "make sure to",
            "make sure that you",
            "be sure to",
        ],
        B,
        P,
        "request framing around an instruction",
        PROMPT,
    ),
    phrase(
        "politeness.feel_free",
        "feel free to",
        "you may",
        B,
        P,
        "“feel free to” means “you may”",
        PROMPT,
    ),
    # --- Aggressive: emphasis and courtesy -------------------------------------------
    Rule(
        "intensifier.word",
        # Not after a negation: "not very good" is weaker than "not good".
        regex.compile(
            rf"(?<!\b(?:not|never|no|n't|n\u2019t)[ \t]+){_LEFT}"
            rf"(?:very|really|extremely|truly|incredibly|totally)[ \t]+(?=\w)",
            regex.I,
        ),
        "",
        A,
        X,
        "an intensifier: removing it drops emphasis, not information",
    ),
    pattern(
        "politeness.thanks",
        r"(?:thank you(?: (?:so|very) much)?(?: in advance)?"
        r"|thanks(?: in advance)?|many thanks)[!.]",
        "",
        A,
        P,
        "a courtesy the model does not need",
        PROMPT,
    ),
]

RULES_BY_ID = {r.id: r for r in RULES}
assert len(RULES_BY_ID) == len(RULES), "duplicate rule id"


def rules_for(mode: Mode, level: Level) -> list[Rule]:
    """Applicable rules, longest patterns first so a phrase wins over its parts."""
    chosen = [r for r in RULES if mode in r.modes and r.level.rank <= level.rank]
    return sorted(chosen, key=lambda r: -len(r.pattern.pattern))
