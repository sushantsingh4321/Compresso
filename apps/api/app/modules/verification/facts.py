"""Deterministic extraction of critical information.

Each extractor finds spans of one kind (negations, numbers, conditions, ...) and gives
each a normalized value, so two phrasings of the same fact compare equal: "1,000" and
"1000", "five" and "5", "don't" and "do not", "in the event that" and "if".

This is pattern matching, not language understanding. It catches lost or added
negations, numbers, names and constraints; it cannot prove that two texts mean the same.
"""

from __future__ import annotations

import enum
from collections.abc import Callable, Iterator
from dataclasses import dataclass

import regex


class FactKind(enum.StrEnum):
    NEGATION = "negation"
    NUMBER = "number"
    QUANTITY = "quantity"
    DATE = "date"
    NAME = "name"
    CONDITION = "condition"
    CONSTRAINT = "constraint"
    FORMAT = "format"
    URL = "url"
    EMAIL = "email"
    CODE = "code"
    PLACEHOLDER = "placeholder"
    MARKUP = "markup"
    QUOTE = "quote"
    QUALIFIER = "qualifier"


@dataclass(frozen=True, slots=True)
class Fact:
    kind: FactKind
    value: str
    start: int
    end: int


FLAGS = regex.IGNORECASE | regex.VERSION1


def _alternation(phrases: list[str]) -> str:
    """Longest phrases first so "only if" wins over "if"."""
    parts = sorted(phrases, key=len, reverse=True)
    return "|".join(regex.escape(p).replace(r"\ ", r"\s+") for p in parts)


def _synonym_extractor(
    kind: FactKind, groups: dict[str, list[str]]
) -> Callable[[str], Iterator[Fact]]:
    lookup = {p: canonical for canonical, phrases in groups.items() for p in phrases}
    pattern = regex.compile(
        rf"(?<![\w'\u2019])(?:{_alternation(list(lookup))})(?![\w'\u2019])", FLAGS
    )

    def extract(text: str) -> Iterator[Fact]:
        for m in pattern.finditer(text):
            key = regex.sub(r"\s+", " ", m.group(0).lower()).replace("\u2019", "'")
            yield Fact(kind, lookup[key], m.start(), m.end())

    return extract


# --- negation -----------------------------------------------------------------------

NEGATIONS: dict[str, list[str]] = {
    "not": ["not", "cannot"],
    "no": ["no", "no one"],
    "never": ["never"],
    "none": ["none"],
    "nothing": ["nothing"],
    "nobody": ["nobody"],
    "nowhere": ["nowhere"],
    "neither": ["neither"],
    "nor": ["nor"],
    "without": ["without", "in the absence of"],
}
_negation_words = _synonym_extractor(FactKind.NEGATION, NEGATIONS)
_NT = regex.compile(r"(?<=\w)n['\u2019]t\b", FLAGS)


#: "not ever" is "never"; "do not hesitate to (ask)" is an invitation, not a prohibition.
_EVER = regex.compile(r"\s+ever\b", FLAGS)
_HESITATE = regex.compile(r"\s+hesitate\b", FLAGS)


def _negations(text: str) -> Iterator[Fact]:
    found = list(_negation_words(text))
    found += [Fact(FactKind.NEGATION, "not", m.start(), m.end()) for m in _NT.finditer(text)]
    for fact in found:
        if fact.value != "not":
            yield fact
        elif _HESITATE.match(text, fact.end):
            continue
        elif _EVER.match(text, fact.end):
            yield Fact(FactKind.NEGATION, "never", fact.start, fact.end)
        else:
            yield fact


# --- conditions and constraints -------------------------------------------------------

CONDITIONS: dict[str, list[str]] = {
    "if": [
        "if",
        "in the event that",
        "in case",
        "provided that",
        "providing that",
        "as long as",
        "on condition that",
        "assuming that",
    ],
    "only if": ["only if"],
    "unless": ["unless"],
    "when": ["when", "whenever"],
    "until": ["until", "till", "until such time as", "until such time that"],
    "except": ["except", "except for", "excluding", "with the exception of"],
    "otherwise": ["otherwise", "else"],
    # Order of steps: "back up before you deploy" is not "back up after you deploy".
    "before": ["before", "prior to", "ahead of", "in advance of"],
    "after": ["after", "following", "subsequent to", "afterwards"],
}

CONSTRAINTS: dict[str, list[str]] = {
    "must": [
        "must",
        "have to",
        "has to",
        "had to",
        "need to",
        "needs to",
        "required to",
        "is required",
        "are required",
        "mandatory",
        "shall",
    ],
    "should": ["should", "ought to"],
    "may": ["may", "you may", "is allowed to", "are allowed to", "feel free to"],
    "always": ["always", "at all times"],
    "only": ["only", "solely", "exclusively"],
    "at least": ["at least", "no less than", "no fewer than", "not less than", "minimum"],
    "at most": ["at most", "no more than", "not more than", "up to", "maximum", "not exceed"],
    "exactly": ["exactly", "precisely"],
    "more than": ["more than", "greater than", "in excess of"],
    "less than": ["less than", "fewer than"],
    # "about", "around", "over" and "under" are left out: far more often they are
    # prepositions ("about the project") than quantifiers.
    "approximately": ["approximately", "roughly"],
    "forbidden": ["forbidden", "prohibited", "not allowed", "not permitted"],
}

#: How often, how sure, how many. Dropping one ("usually", "most", "may") turns a
#: tendency into a rule or a part into a whole. Each group is its own value, so
#: "often" -> "usually" is reported too.
QUALIFIERS: dict[str, list[str]] = {
    "usually": ["usually", "typically", "generally", "normally", "as a rule", "in most cases"],
    "often": ["often", "frequently", "oftentimes"],
    "sometimes": ["sometimes", "occasionally", "at times", "from time to time"],
    "rarely": ["rarely", "seldom", "hardly ever"],
    "possibly": ["might", "possibly", "perhaps", "maybe"],
    "probably": ["probably", "likely", "most likely"],
    "almost": ["almost", "nearly", "virtually"],
    "most": ["most", "most of", "the majority of", "the vast majority of", "a majority of"],
    "many": ["many", "numerous", "a large number of", "a great many", "a lot of", "lots of"],
    "several": ["several", "a number of"],
    "mostly": [
        "mostly",
        "for the most part",
        "largely",
        "mainly",
        "predominantly",
        "chiefly",
        "primarily",
    ],
    "a few": ["a few", "a couple of"],
    "few": ["few"],
    "some": ["some"],
    "all": ["all", "all of", "every", "each", "everyone", "everybody", "everything"],
}

FORMATS: dict[str, list[str]] = {
    "json": ["json"],
    "yaml": ["yaml"],
    "xml": ["xml"],
    "csv": ["csv"],
    "markdown": ["markdown"],
    "html": ["html"],
    "table": ["table", "tables"],
    "bullet list": ["bullet", "bullets", "bullet points", "bullet point", "bulleted list"],
    "numbered list": ["numbered list", "numbered"],
    "code block": ["code block", "code blocks"],
    "plain text": ["plain text"],
}

_condition_words = _synonym_extractor(FactKind.CONDITION, CONDITIONS)
_qualifier_words = _synonym_extractor(FactKind.QUALIFIER, QUALIFIERS)
#: "at most" and "at all (times)" are constraints, not quantifiers.
_AT = regex.compile(r"\bat\s+$", FLAGS)


def _qualifiers(text: str) -> Iterator[Fact]:
    for fact in _qualifier_words(text):
        if fact.value in ("most", "all") and _AT.search(text, 0, fact.start):
            continue
        yield fact


#: "else" after a pronoun ("anything else", "someone else") means "other", not "otherwise".
_OTHER_ELSE = regex.compile(
    r"\b(?:any|some|no|every|what|who|whom|where|how|anything|something|nothing|everything"
    r"|anyone|someone|everyone|nobody|somebody|anybody|everybody|anywhere|somewhere"
    r"|nowhere|everywhere|little|much)\s+$",
    FLAGS,
)


#: "before (doing) anything else" only says "first"; it orders nothing in particular.
_ANYTHING_ELSE = regex.compile(r"\s+(?:(?:doing|you\s+do)\s+)?anything\s+else\b", FLAGS)


def _conditions(text: str) -> Iterator[Fact]:
    for fact in _condition_words(text):
        if fact.value == "before" and _ANYTHING_ELSE.match(text, fact.end):
            continue
        if fact.value == "otherwise" and text[fact.start : fact.end].lower() == "else":
            if _OTHER_ELSE.search(text, max(0, fact.start - 20), fact.start):
                continue
        yield fact


_constraints = _synonym_extractor(FactKind.CONSTRAINT, CONSTRAINTS)
_formats = _synonym_extractor(FactKind.FORMAT, FORMATS)


# --- numbers, quantities and dates ----------------------------------------------------

NUMBER_WORDS = {
    "zero": 0,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
    "seventeen": 17,
    "eighteen": 18,
    "nineteen": 19,
    "twenty": 20,
    "thirty": 30,
    "forty": 40,
    "fifty": 50,
    "sixty": 60,
    "seventy": 70,
    "eighty": 80,
    "ninety": 90,
    "hundred": 100,
    "thousand": 1000,
    "million": 1_000_000,
    "billion": 1_000_000_000,
    "dozen": 12,
    "twice": 2,
    "half": 0.5,
}
_TENS = "twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety"
_UNITS_WORDS = "one|two|three|four|five|six|seven|eight|nine"
_WORDS = "|".join(sorted(NUMBER_WORDS, key=len, reverse=True))
_NUMBER_WORD = regex.compile(
    rf"(?<![\w-])(?:(?:{_TENS})-(?:{_UNITS_WORDS})|{_WORDS})(?![\w-])",
    FLAGS,
)
_DIGITS = r"[-+\u2212]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
_NUMBER = regex.compile(rf"(?<![\w.,]){_DIGITS}(?![\w])|(?<![\w.,])\.\d+(?![\w])")
UNITS = (
    r"%|percent|per\s+cent|kg|g|mg|lb|lbs|oz|km|m|cm|mm|mi|miles?|ft|feet|foot|in|inch(?:es)?"
    r"|l|ml|litres?|liters?|ms|s|sec|secs|seconds?|mins?|minutes?|h|hrs?|hours?|days?|weeks?"
    r"|months?|years?|kb|mb|gb|tb|kib|mib|gib|px|pt|em|rem|°c|°f|c|f|usd|eur|gbp|inr|tokens?"
    r"|words?|characters?|chars?|sentences?|paragraphs?|items?|times|x"
)
_QUANTITY = regex.compile(
    rf"(?:[$€£₹¥]\s?{_DIGITS}(?:\s?(?:k|m|bn|million|billion|thousand))?(?![\w])"
    rf"|(?<![\w.,]){_DIGITS}\s?(?:{UNITS})(?![\w]))",
    FLAGS,
)
MONTHS = (
    "january|february|march|april|may|june|july|august|september|october|november|december"
    "|jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec"
)
WEEKDAYS = "monday|tuesday|wednesday|thursday|friday|saturday|sunday"
_DATE = regex.compile(
    rf"(?<![\w])(?:"
    rf"\d{{4}}-\d{{2}}-\d{{2}}(?:[T ]\d{{2}}:\d{{2}}(?::\d{{2}})?)?"
    rf"|\d{{1,2}}[/.]\d{{1,2}}[/.]\d{{2,4}}"
    rf"|(?:{MONTHS})\.?\s+\d{{1,2}}(?:st|nd|rd|th)?(?:,?\s+\d{{4}})?"
    rf"|\d{{1,2}}(?:st|nd|rd|th)?\s+(?:of\s+)?(?:{MONTHS})\.?(?:,?\s+\d{{4}})?"
    rf"|(?:{MONTHS})\.?\s+\d{{4}}"
    rf"|(?:{WEEKDAYS})"
    rf"|\d{{1,2}}:\d{{2}}(?:\s?[ap]\.?m\.?)?"
    rf"|\d{{1,2}}\s?[ap]\.?m\.?"
    rf"|(?:today|tomorrow|yesterday|tonight)"
    rf")(?![\w])",
    FLAGS,
)


def _norm_number(raw: str) -> str:
    s = raw.replace(",", "").replace("\u2212", "-").lstrip("+")
    try:
        value = float(s)
    except ValueError:
        return s
    return str(int(value)) if value.is_integer() else repr(value)


def _numbers(text: str) -> Iterator[Fact]:
    for m in _NUMBER.finditer(text):
        yield Fact(FactKind.NUMBER, _norm_number(m.group(0)), m.start(), m.end())
    for m in _NUMBER_WORD.finditer(text):
        word = m.group(0).lower()
        if "-" in word:
            tens, unit = word.split("-")
            value: float = NUMBER_WORDS[tens] + NUMBER_WORDS[unit]
        else:
            value = NUMBER_WORDS[word]
        if word == "one":
            # "one" is usually a pronoun ("the one that ..."); a number only before a noun
            # is not decidable without parsing, so it is skipped rather than guessed.
            continue
        yield Fact(FactKind.NUMBER, _norm_number(str(value)), m.start(), m.end())


def _quantities(text: str) -> Iterator[Fact]:
    for m in _QUANTITY.finditer(text):
        value = regex.sub(r"\s+", "", m.group(0).lower()).replace(",", "")
        yield Fact(FactKind.QUANTITY, value, m.start(), m.end())


def _dates(text: str) -> Iterator[Fact]:
    for m in _DATE.finditer(text):
        value = regex.sub(r"\s+", " ", m.group(0).lower().replace(".", ""))
        yield Fact(FactKind.DATE, value, m.start(), m.end())


# --- literal spans that must survive verbatim -------------------------------------------

_URL = regex.compile(r"\b(?:https?://|www\.)[^\s<>\"'`]+", FLAGS)
_EMAIL = regex.compile(r"(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_FENCE = regex.compile(r"^([ \t]*)(`{3,}|~{3,})[^\n]*\n.*?^\1\2[ \t]*$", regex.M | regex.S)
_INLINE_CODE = regex.compile(r"(?<!`)(`{1,2})(?!`)[^`\n]+?(?<!`)\1(?!`)")
_PLACEHOLDER = regex.compile(
    r"\{\{[^{}\n]{1,80}\}\}|\$\{[^{}\n]{1,80}\}|\{[A-Za-z_][\w.\-]{0,60}\}|\[\[[^\[\]\n]{1,80}\]\]"
    r"|\[[A-Z][A-Z0-9_ ]{1,40}\]|%\([A-Za-z_]\w*\)[sdif]|%[sdif](?!\w)"
)
_MARKUP = regex.compile(r"</?[A-Za-z][\w:.\-]*(?:\s[^<>\n]*?)?/?>")
_QUOTE = regex.compile(r"\"[^\"\n]{1,300}\"|“[^”\n]{1,300}”")


def _strip_url(raw: str) -> str:
    return raw.rstrip(".,;:!?)]}'\"")


def _urls(text: str) -> Iterator[Fact]:
    for m in _URL.finditer(text):
        value = _strip_url(m.group(0))
        yield Fact(FactKind.URL, value, m.start(), m.start() + len(value))


def _emails(text: str) -> Iterator[Fact]:
    for m in _EMAIL.finditer(text):
        yield Fact(FactKind.EMAIL, m.group(0).lower(), m.start(), m.end())


def _code(text: str) -> Iterator[Fact]:
    fenced: list[tuple[int, int]] = []
    for m in _FENCE.finditer(text):
        fenced.append((m.start(), m.end()))
        yield Fact(FactKind.CODE, m.group(0).strip(), m.start(), m.end())
    for m in _INLINE_CODE.finditer(text):
        if any(s <= m.start() < e for s, e in fenced):
            continue
        yield Fact(FactKind.CODE, m.group(0), m.start(), m.end())


def _simple(kind: FactKind, pattern: regex.Pattern[str]) -> Callable[[str], Iterator[Fact]]:
    def extract(text: str) -> Iterator[Fact]:
        for m in pattern.finditer(text):
            yield Fact(kind, m.group(0), m.start(), m.end())

    return extract


# --- names ---------------------------------------------------------------------------

_CAPWORD = r"\p{Lu}[\p{L}\p{M}'\u2019\-]*"
_CAPITALIZED = regex.compile(
    rf"(?<![\w'\u2019])(?:{_CAPWORD}|\p{{Lu}}{{2,}}\d*)"
    rf"(?:\s+(?:of\s+|the\s+|de\s+|van\s+)?{_CAPWORD})*(?![\w])"
)
_SENTENCE_START = regex.compile(r"(?:^|[.!?:;]\s+|\n\s*(?:[-*+•>#]+\s+|\d+[.)]\s+)?|[\"“(]\s*)$")
NOT_NAMES = {
    "i",
    "i'm",
    "i've",
    "i'd",
    "i'll",
    "ok",
    "okay",
}


def _names(text: str) -> Iterator[Fact]:
    """Capitalized words that are not just sentence-initial.

    A sentence-initial word counts only if the same word also appears capitalized
    mid-sentence somewhere in the text, which is the best evidence available without
    a parser that it is a name rather than an ordinary word.
    """
    found: list[tuple[str, int, int, bool]] = []
    for m in _CAPITALIZED.finditer(text):
        value = regex.sub(r"\s+", " ", m.group(0))
        if value.lower() in NOT_NAMES:
            continue
        at_start = bool(_SENTENCE_START.search(text[max(0, m.start() - 12) : m.start()]))
        if at_start and " " in value:
            # Drop the sentence-initial word and keep the rest ("Yesterday Alice Smith").
            first, rest = value.split(" ", 1)
            offset = m.start() + len(first) + 1
            found.append((rest, offset, m.end(), False))
            found.append((first, m.start(), m.start() + len(first), True))
            continue
        found.append((value, m.start(), m.end(), at_start))
    mid_sentence = {v.split(" ")[0] for v, _, _, at_start in found if not at_start}
    for value, start, end, at_start in found:
        if at_start and value not in mid_sentence:
            continue
        yield Fact(FactKind.NAME, value, start, end)


EXTRACTORS: dict[FactKind, Callable[[str], Iterator[Fact]]] = {
    FactKind.NEGATION: _negations,
    FactKind.NUMBER: _numbers,
    FactKind.QUANTITY: _quantities,
    FactKind.DATE: _dates,
    FactKind.NAME: _names,
    FactKind.CONDITION: _conditions,
    FactKind.CONSTRAINT: _constraints,
    FactKind.QUALIFIER: _qualifiers,
    FactKind.FORMAT: _formats,
    FactKind.URL: _urls,
    FactKind.EMAIL: _emails,
    FactKind.CODE: _code,
    FactKind.PLACEHOLDER: _simple(FactKind.PLACEHOLDER, _PLACEHOLDER),
    FactKind.MARKUP: _simple(FactKind.MARKUP, _MARKUP),
    FactKind.QUOTE: _simple(FactKind.QUOTE, _QUOTE),
}


def extract(text: str, kinds: frozenset[FactKind] | None = None) -> list[Fact]:
    facts: list[Fact] = []
    for kind, extractor in EXTRACTORS.items():
        if kinds is None or kind in kinds:
            facts.extend(extractor(text))
    facts.sort(key=lambda f: (f.start, f.end))
    return facts
