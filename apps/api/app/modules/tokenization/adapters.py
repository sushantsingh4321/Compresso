"""Tokenizer adapters. Each one wraps an official implementation; none estimates."""

from __future__ import annotations

import asyncio
import json
from functools import cache
from pathlib import Path
from typing import Any

import anthropic
import sentencepiece as spm
import tiktoken
from tokenizers import CompiledTokenizer, Tokenizer

from app.modules.tokenization.assets import Asset, AssetStore
from app.modules.tokenization.base import (
    CountKind,
    Token,
    Tokenization,
    TokenizerFailed,
    TokenizerUnavailable,
    spans_from_byte_offsets,
    spans_from_token_bytes,
)

BOUNDARY_NOTE = (
    "Token boundaries could not be reconstructed exactly for this text, so only the "
    "count and token IDs are shown."
)


class TiktokenAdapter:
    """OpenAI tokenizers via tiktoken. Exact, with IDs and byte-accurate boundaries."""

    def __init__(self, tokenizer_id: str, encoding_name: str) -> None:
        self.id = tokenizer_id
        self.encoding_name = encoding_name

    @staticmethod
    @cache
    def _encoding(name: str) -> tiktoken.Encoding:
        return tiktoken.get_encoding(name)

    def _run(self, text: str) -> Tokenization:
        try:
            enc = self._encoding(self.encoding_name)
        except Exception as exc:  # network failure fetching the encoding file
            raise TokenizerUnavailable(
                "tokenizer_not_installed", f"The {self.encoding_name} encoding is unavailable."
            ) from exc
        # encode_ordinary: special-token strings in user text are counted as plain text,
        # which is how the OpenAI API treats user content.
        ids = enc.encode_ordinary(text)
        chunks = [enc.decode_single_token_bytes(i) for i in ids]
        tokens = spans_from_token_bytes(text, chunks, ids)
        notes = [] if tokens is not None else [BOUNDARY_NOTE]
        return Tokenization(len(ids), CountKind.EXACT_LOCAL, tokens, notes)

    async def tokenize(self, text: str) -> Tokenization:
        return await asyncio.to_thread(self._run, text)


class SentencePieceAdapter:
    """SentencePiece model files (Gemma 3, used for Gemini 2.x and 3 preview)."""

    def __init__(self, tokenizer_id: str, asset: Asset, store: AssetStore, note: str) -> None:
        self.id = tokenizer_id
        self.asset = asset
        self.store = store
        self.note = note
        self._processor: spm.SentencePieceProcessor | None = None
        self._lock = asyncio.Lock()

    async def _load(self) -> spm.SentencePieceProcessor:
        if self._processor is None:
            async with self._lock:
                if self._processor is None:
                    path = await self.store.ensure(self.asset)
                    self._processor = await asyncio.to_thread(
                        spm.SentencePieceProcessor, model_file=str(path)
                    )
        return self._processor

    def _run(self, sp: spm.SentencePieceProcessor, text: str) -> Tokenization:
        proto: Any = sp.encode(text, out_type="proto")
        pieces = list(proto.pieces)
        ids = [int(p.id) for p in pieces]
        tokens = spans_from_byte_offsets(text, [(int(p.begin), int(p.end)) for p in pieces], ids)
        notes = [self.note] + ([] if tokens is not None else [BOUNDARY_NOTE])
        return Tokenization(len(ids), CountKind.EXACT_LOCAL, tokens, notes)

    async def tokenize(self, text: str) -> Tokenization:
        sp = await self._load()
        return await asyncio.to_thread(self._run, sp, text)


def _bytes_to_unicode() -> dict[str, int]:
    """Inverse of the GPT-2 byte-level alphabet used by byte-level BPE tokenizers."""
    bs = list(range(ord("!"), ord("~") + 1))
    bs += list(range(ord("¡"), ord("¬") + 1)) + list(range(ord("®"), ord("ÿ") + 1))
    cs = bs[:]
    n = 0
    for b in range(256):
        if b not in bs:
            bs.append(b)
            cs.append(256 + n)
            n += 1
    return {chr(c): b for b, c in zip(bs, cs, strict=True)}


_BYTE_DECODER = _bytes_to_unicode()


class HuggingFaceAdapter:
    """``tokenizer.json`` files (Gemma 4, Llama 3, Llama 4) via the tokenizers library.

    tokenizers 1.x does not return offsets, so each token's bytes are rebuilt from its
    vocabulary entry and checked against the input before boundaries are reported.
    """

    def __init__(self, tokenizer_id: str, asset: Asset, store: AssetStore, note: str) -> None:
        self.id = tokenizer_id
        self.asset = asset
        self.store = store
        self.note = note
        self._compiled: CompiledTokenizer | None = None
        self._byte_level = False
        self._lock = asyncio.Lock()

    async def _load(self) -> CompiledTokenizer:
        if self._compiled is None:
            async with self._lock:
                if self._compiled is None:
                    path = await self.store.ensure(self.asset)
                    self._compiled, self._byte_level = await asyncio.to_thread(_load_hf, path)
        return self._compiled

    def _piece_bytes(self, piece: str) -> bytes:
        if self._byte_level:
            return bytes(_BYTE_DECODER[c] for c in piece if c in _BYTE_DECODER)
        if len(piece) == 6 and piece.startswith("<0x") and piece.endswith(">"):
            return bytes([int(piece[3:5], 16)])
        return piece.replace("\u2581", " ").encode("utf-8")

    def _run(self, tk: CompiledTokenizer, text: str) -> Tokenization:
        encoding = tk.encode(text, add_special_tokens=False)
        ids = list(encoding.ids)
        chunks = [self._piece_bytes(tk.id_to_token(i) or "") for i in ids]
        tokens = spans_from_token_bytes(text, chunks, ids)
        notes = [self.note] + ([] if tokens is not None else [BOUNDARY_NOTE])
        return Tokenization(len(ids), CountKind.EXACT_LOCAL, tokens, notes)

    async def tokenize(self, text: str) -> Tokenization:
        tk = await self._load()
        return await asyncio.to_thread(self._run, tk, text)


def _load_hf(path: Path) -> tuple[CompiledTokenizer, bool]:
    config = json.loads(path.read_text(encoding="utf-8"))
    decoder = json.dumps(config.get("decoder") or {})
    byte_level = '"ByteLevel"' in decoder
    return Tokenizer.from_file(str(path)).compile(), byte_level


class AnthropicCountAdapter:
    """Claude token counts from Anthropic's count_tokens endpoint (official SDK).

    Provider-reported: the API returns a count only, without token IDs or boundaries,
    and the count includes the few tokens the API adds to frame a user message.
    """

    NOTE = (
        "Reported by Anthropic's token-counting API. It includes the few tokens Anthropic "
        "adds to frame a user message, and does not expose token IDs or boundaries."
    )

    def __init__(self, tokenizer_id: str, model_id: str, api_key: str | None) -> None:
        self.id = tokenizer_id
        self.model_id = model_id
        self._client = (
            anthropic.AsyncAnthropic(api_key=api_key, max_retries=2, timeout=15.0)
            if api_key
            else None
        )

    async def tokenize(self, text: str) -> Tokenization:
        if self._client is None:
            raise TokenizerUnavailable(
                "provider_not_configured",
                "Claude token counts need Anthropic API credentials on the server.",
            )
        try:
            result = await self._client.messages.count_tokens(
                model=self.model_id, messages=[{"role": "user", "content": text}]
            )
        except anthropic.NotFoundError as exc:
            raise TokenizerFailed(
                "model_not_found", "Anthropic does not recognise this model."
            ) from exc
        except anthropic.RateLimitError as exc:
            raise TokenizerFailed(
                "provider_rate_limited", "Anthropic rate-limited the count request."
            ) from exc
        except anthropic.AuthenticationError as exc:
            raise TokenizerUnavailable(
                "provider_auth_failed", "The server's Anthropic credentials were rejected."
            ) from exc
        except anthropic.APIStatusError as exc:
            raise TokenizerFailed(
                "provider_error", f"Anthropic returned an error ({exc.status_code})."
            ) from exc
        except anthropic.APIConnectionError as exc:
            raise TokenizerFailed("provider_unreachable", "Could not reach Anthropic.") from exc
        return Tokenization(result.input_tokens, CountKind.PROVIDER_REPORTED, None, [self.NOTE])


__all__ = [
    "AnthropicCountAdapter",
    "HuggingFaceAdapter",
    "SentencePieceAdapter",
    "TiktokenAdapter",
    "Token",
]
