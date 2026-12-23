"""Deterministic text statistics and token attribution.

Nothing here calls a model. Word-to-token attribution is derived from real tokenizer
boundaries and is marked "shared" whenever a token spans more than one word, because
tokens do not always align with words.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass

import regex

from app.modules.tokenization.base import Token

_GRAPHEME = regex.compile(r"\X")
# Letters/numbers with attached marks; apostrophes join contractions. Deliberately not
# ``\w``: in the regex module that includes join controls such as the ZWJ in emoji.
_WORD = regex.compile(r"[\p{L}\p{N}][\p{L}\p{M}\p{N}\p{Pc}]*(?:['\u2019][\p{L}\p{M}\p{N}]+)*")
# ASCII and CJK sentence-final punctuation (full stop, ellipsis, ideographic full stop,
# fullwidth ! and ?).
_SENTENCE_END = regex.compile(r"[.!?\u2026\u3002\uff01\uff1f]+(?=\s|$)")

EXPENSIVE_MIN_TOKENS = 3
MAX_EXPENSIVE_WORDS = 25
MAX_REPEATED_PHRASES = 15
MIN_PHRASE_WORDS = 3
MAX_PHRASE_WORDS = 80


@dataclass(frozen=True, slots=True)
class TextStats:
    characters: int
    code_points: int
    words: int
    sentences: int
    lines: int


@dataclass(frozen=True, slots=True)
class Word:
    start: int
    end: int
    text: str


@dataclass(frozen=True, slots=True)
class WordTokens:
    word: Word
    token_start: int  # index of first overlapping token
    token_end: int  # exclusive
    shared: bool  # at least one overlapping token also overlaps another word

    @property
    def token_count(self) -> int:
        return self.token_end - self.token_start


@dataclass(frozen=True, slots=True)
class ExpensiveWord:
    text: str
    occurrences: int
    tokens_min: int
    tokens_max: int
    tokens_total: int
    exact: bool  # every occurrence has exclusive tokens


@dataclass(frozen=True, slots=True)
class RepeatedPhrase:
    text: str
    occurrences: int
    tokens_per_occurrence: int
    #: Tokens spent on the repeats beyond the first occurrence.
    repeat_tokens: int
    first_start: int
    first_end: int


def words_in(text: str) -> list[Word]:
    return [Word(m.start(), m.end(), m.group()) for m in _WORD.finditer(text)]


def text_stats(text: str, words: Sequence[Word] | None = None) -> TextStats:
    if not text:
        return TextStats(0, 0, 0, 0, 0)
    words = words if words is not None else words_in(text)
    sentences = len(_SENTENCE_END.findall(text))
    # Trailing text without terminal punctuation is still a sentence.
    tail = _SENTENCE_END.split(text)[-1] if sentences else text
    if tail.strip():
        sentences += 1
    return TextStats(
        characters=sum(1 for _ in _GRAPHEME.finditer(text)),
        code_points=len(text),
        words=len(words),
        sentences=sentences,
        lines=len(regex.split(r"\r\n|\r|\n", text)),
    )


def attribute_words(words: Sequence[Word], tokens: Sequence[Token]) -> list[WordTokens]:
    """Map each word to the contiguous run of tokens that overlap it."""
    if not tokens:
        return []
    owners: list[int] = [0] * len(tokens)  # words overlapped by each token
    ranges: list[tuple[int, int]] = []
    t = 0
    for w in words:
        while t < len(tokens) and tokens[t].end <= w.start:
            t += 1
        first = t
        k = t
        while k < len(tokens) and tokens[k].start < w.end:
            if tokens[k].end > w.start and tokens[k].end > tokens[k].start:
                owners[k] += 1
            k += 1
        ranges.append((first, k))
        # A token can straddle into the next word, so don't advance past it.
        t = max(first, k - 1)
    return [
        WordTokens(w, s, e, shared=any(owners[i] > 1 for i in range(s, e)))
        for w, (s, e) in zip(words, ranges, strict=True)
    ]


def expensive_words(attributed: Sequence[WordTokens]) -> list[ExpensiveWord]:
    groups: dict[str, list[WordTokens]] = defaultdict(list)
    for wt in attributed:
        groups[wt.word.text.lower()].append(wt)
    out: list[ExpensiveWord] = []
    for occ in groups.values():
        counts = [o.token_count for o in occ]
        if max(counts) < EXPENSIVE_MIN_TOKENS:
            continue
        out.append(
            ExpensiveWord(
                text=occ[0].word.text,
                occurrences=len(occ),
                tokens_min=min(counts),
                tokens_max=max(counts),
                tokens_total=sum(counts),
                exact=not any(o.shared for o in occ),
            )
        )
    out.sort(key=lambda e: (-e.tokens_total, -e.tokens_max, e.text.lower()))
    return out[:MAX_EXPENSIVE_WORDS]


def tokens_in_span(tokens: Sequence[Token], start: int, end: int) -> int:
    return sum(1 for tk in tokens if tk.start < end and tk.end > start and tk.end > tk.start)


def repeated_phrases(
    text: str, words: Sequence[Word], tokens: Sequence[Token]
) -> list[RepeatedPhrase]:
    """Maximal exact repeats of 3+ word sequences (case-insensitive).

    Repeats are grown one word at a time from repeated shorter sequences, and only the
    longest repeat covering a region is reported (not every window inside it).
    """
    lowered = [w.text.lower() for w in words]
    n_words = len(words)
    by_length: list[tuple[int, list[int]]] = []  # (n, starts)
    candidates: list[int] = list(range(n_words))
    n = MIN_PHRASE_WORDS
    while n <= MAX_PHRASE_WORDS:
        positions: dict[tuple[str, ...], list[int]] = defaultdict(list)
        for i in candidates:
            if i + n > n_words:
                continue
            key = tuple(lowered[i : i + n])
            starts = positions[key]
            if starts and starts[-1] + n > i:
                continue  # overlapping occurrence of the same phrase
            starts.append(i)
        repeated = [starts for starts in positions.values() if len(starts) >= 2]
        if not repeated:
            break
        by_length.extend((n, starts) for starts in repeated)
        candidates = sorted({i for starts in repeated for i in starts})
        n += 1

    covered: set[int] = set()
    found: list[RepeatedPhrase] = []
    for n, starts in sorted(by_length, key=lambda item: -item[0]):
        if all(all(j in covered for j in range(s, s + n)) for s in starts):
            continue
        first = starts[0]
        span_start, span_end = words[first].start, words[first + n - 1].end
        cost = tokens_in_span(tokens, span_start, span_end)
        found.append(
            RepeatedPhrase(
                text=text[span_start:span_end],
                occurrences=len(starts),
                tokens_per_occurrence=cost,
                repeat_tokens=cost * (len(starts) - 1),
                first_start=span_start,
                first_end=span_end,
            )
        )
        for s in starts:
            covered.update(range(s, s + n))
    found.sort(key=lambda p: (-p.repeat_tokens, -p.occurrences, p.first_start))
    return found[:MAX_REPEATED_PHRASES]
