from app.modules.tokenization.analysis import (
    attribute_words,
    expensive_words,
    repeated_phrases,
    text_stats,
    words_in,
)
from app.modules.tokenization.base import Token


def toks(*spans: tuple[int, int]) -> list[Token]:
    return [Token(i, i, s, e) for i, (s, e) in enumerate(spans)]


def test_text_stats_counts_graphemes_words_sentences() -> None:
    s = text_stats("Hi there. 👨‍👩‍👧 is one character!\nSecond line")
    assert s.characters == len("Hi there. ") + 1 + len(" is one character!\nSecond line")
    assert s.words == 7  # Hi there is one character Second line
    assert s.sentences == 3
    assert s.lines == 2


def test_attribution_marks_tokens_spanning_two_words_as_shared() -> None:
    text = "ab cd"
    words = words_in(text)
    # token 1 spans "b c" -> covers both words
    attributed = attribute_words(words, toks((0, 1), (1, 4), (4, 5)))
    assert [(a.token_start, a.token_end, a.shared) for a in attributed] == [
        (0, 2, True),
        (1, 3, True),
    ]


def test_attribution_exact_when_tokens_align() -> None:
    text = "use available resources"
    words = words_in(text)
    tokens = toks((0, 3), (3, 13), (13, 18), (18, 23))  # " available" split in "res"+"ources"
    attributed = attribute_words(words, tokens)
    assert [(a.token_count, a.shared) for a in attributed] == [(1, False), (1, False), (2, False)]


def test_expensive_words_need_three_tokens() -> None:
    text = "aforementioned and aforementioned"
    words = words_in(text)
    tokens = toks((0, 4), (4, 9), (9, 14), (14, 18), (18, 23), (23, 28), (28, 33))
    result = expensive_words(attribute_words(words, tokens))
    assert len(result) == 1
    e = result[0]
    assert (e.text, e.occurrences, e.tokens_total, e.exact) == ("aforementioned", 2, 6, True)


def test_repeated_phrases_prefers_longest() -> None:
    text = "make sure you respond politely. make sure you respond politely."
    words = words_in(text)
    tokens = [Token(i, i, w.start, w.end) for i, w in enumerate(words)]
    phrases = repeated_phrases(text, words, tokens)
    assert phrases[0].text == "make sure you respond politely"
    assert phrases[0].occurrences == 2
    assert phrases[0].repeat_tokens == 5
    # sub-phrases of the reported one are not repeated as separate findings
    assert all("sure you respond" != p.text for p in phrases)


def test_repeated_phrases_reports_maximal_repeat_once() -> None:
    sentence = "Please make sure that you always respond in valid JSON."
    text = f"{sentence} Something else here. {sentence}"
    words = words_in(text)
    tokens = [Token(i, i, w.start, w.end) for i, w in enumerate(words)]
    phrases = repeated_phrases(text, words, tokens)
    assert [p.text for p in phrases] == ["Please make sure that you always respond in valid JSON"]
    assert phrases[0].repeat_tokens == 10
