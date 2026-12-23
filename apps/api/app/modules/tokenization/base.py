"""Core types shared by every tokenizer adapter."""

from __future__ import annotations

import enum
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Protocol


class CountKind(enum.StrEnum):
    #: Produced locally by the tokenizer the model uses. Token IDs are real.
    EXACT_LOCAL = "exact_local"
    #: Returned by the provider's token-counting API. No IDs or boundaries.
    PROVIDER_REPORTED = "provider_reported"
    #: Approximation. Never shown as exact. (No adapter produces this yet.)
    ESTIMATED = "estimated"


class TokenizerUnavailable(Exception):
    """The tokenizer cannot run in this deployment (missing asset or credentials)."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class TokenizerFailed(Exception):
    """The tokenizer or provider failed while processing this request."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True, slots=True)
class Token:
    index: int
    id: int | None
    #: Character offsets into the original text (Python str indices, i.e. code points).
    start: int
    end: int
    #: True when the token boundary falls inside a character (e.g. one byte of a
    #: multi-byte UTF-8 character). The character range then covers the whole character.
    partial: bool = False
    #: Raw bytes of the token, hex-encoded; only set for partial tokens.
    bytes_hex: str | None = None


@dataclass(slots=True)
class Tokenization:
    count: int
    kind: CountKind
    #: None when the tokenizer only reports a count, or when boundaries could not be
    #: reconstructed exactly (see ``notes``).
    tokens: list[Token] | None
    notes: list[str] = field(default_factory=list)


class Tokenizer(Protocol):
    id: str

    async def tokenize(self, text: str) -> Tokenization: ...


def spans_from_token_bytes(
    text: str, token_bytes: Sequence[bytes], ids: Sequence[int] | None
) -> list[Token] | None:
    """Turn per-token byte strings into character spans.

    Returns None unless the tokens concatenate to exactly ``text`` encoded as UTF-8:
    boundaries are only reported when they are provably correct.
    """
    data = text.encode("utf-8")
    if b"".join(token_bytes) != data:
        return None
    char_of_byte = _char_index_of_each_byte(text, len(data))
    char_starts = _char_start_bytes(text)
    tokens: list[Token] = []
    pos = 0
    for i, chunk in enumerate(token_bytes):
        bs, be = pos, pos + len(chunk)
        pos = be
        if be == bs:  # zero-width token (rare; e.g. some special tokens)
            c = char_of_byte[bs] if bs < len(data) else len(text)
            tokens.append(Token(i, ids[i] if ids else None, c, c))
            continue
        start = char_of_byte[bs]
        end = char_of_byte[be - 1] + 1
        partial = bs not in char_starts or (be < len(data) and be not in char_starts)
        tokens.append(
            Token(
                index=i,
                id=ids[i] if ids else None,
                start=start,
                end=end,
                partial=partial,
                bytes_hex=chunk.hex(" ") if partial else None,
            )
        )
    return tokens


def spans_from_byte_offsets(
    text: str, offsets: Sequence[tuple[int, int]], ids: Sequence[int]
) -> list[Token] | None:
    """Like :func:`spans_from_token_bytes` but from (begin, end) byte offsets.

    Requires the offsets to tile the UTF-8 encoding of ``text`` contiguously.
    """
    data = text.encode("utf-8")
    pos = 0
    chunks: list[bytes] = []
    for bs, be in offsets:
        if bs != pos or be < bs or be > len(data):
            return None
        chunks.append(data[bs:be])
        pos = be
    if pos != len(data):
        return None
    return spans_from_token_bytes(text, chunks, ids)


def _char_index_of_each_byte(text: str, n_bytes: int) -> list[int]:
    out = [0] * n_bytes
    pos = 0
    for ci, ch in enumerate(text):
        width = len(ch.encode("utf-8"))
        for k in range(width):
            out[pos + k] = ci
        pos += width
    return out


def _char_start_bytes(text: str) -> set[int]:
    starts: set[int] = set()
    pos = 0
    for ch in text:
        starts.add(pos)
        pos += len(ch.encode("utf-8"))
    starts.add(pos)
    return starts
