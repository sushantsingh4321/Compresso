from app.modules.tokenization.base import spans_from_byte_offsets, spans_from_token_bytes


def test_ascii_spans() -> None:
    tokens = spans_from_token_bytes("hello world", [b"hello", b" world"], [1, 2])
    assert tokens is not None
    assert [(t.start, t.end, t.partial) for t in tokens] == [(0, 5, False), (5, 11, False)]


def test_token_splitting_a_multibyte_character_is_partial() -> None:
    text = "a日b"  # 日 is 3 bytes: e6 97 a5
    tokens = spans_from_token_bytes(text, [b"a\xe6", b"\x97\xa5b"], [1, 2])
    assert tokens is not None
    # Both tokens claim the character they touch, and both are flagged.
    assert [(t.start, t.end, t.partial) for t in tokens] == [(0, 2, True), (1, 3, True)]
    assert tokens[0].bytes_hex == "61 e6"


def test_mismatched_bytes_report_no_boundaries() -> None:
    assert spans_from_token_bytes("abc", [b"ab", b"x"], [1, 2]) is None


def test_byte_offsets_must_tile_input() -> None:
    assert spans_from_byte_offsets("abcd", [(0, 2), (2, 4)], [1, 2]) is not None
    assert spans_from_byte_offsets("abcd", [(0, 2), (3, 4)], [1, 2]) is None  # gap
    assert spans_from_byte_offsets("abcd", [(0, 2)], [1]) is None  # short
