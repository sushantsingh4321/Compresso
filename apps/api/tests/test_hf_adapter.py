"""HuggingFace adapter logic on a synthetic byte-level BPE tokenizer (Llama 3 style).

The real Llama tokenizers are gated, so the adapter's byte-level path is tested with a
minimal tokenizer.json built here: every byte is its own token.
"""

from __future__ import annotations

import json
from pathlib import Path

from app.modules.tokenization.adapters import HuggingFaceAdapter, _bytes_to_unicode
from app.modules.tokenization.assets import Asset, AssetStore


def _byte_level_tokenizer_json() -> str:
    alphabet = sorted(_bytes_to_unicode().items(), key=lambda kv: kv[1])
    vocab = {ch: i for i, (ch, _) in enumerate(alphabet)}
    return json.dumps(
        {
            "version": "1.0",
            "truncation": None,
            "padding": None,
            "added_tokens": [],
            "normalizer": None,
            "pre_tokenizer": {
                "type": "ByteLevel",
                "add_prefix_space": False,
                "trim_offsets": True,
                "use_regex": True,
            },
            "post_processor": None,
            "decoder": {
                "type": "ByteLevel",
                "add_prefix_space": True,
                "trim_offsets": True,
                "use_regex": True,
            },
            "model": {
                "type": "BPE",
                "dropout": None,
                "unk_token": None,
                "continuing_subword_prefix": None,
                "end_of_word_suffix": None,
                "fuse_unk": False,
                "byte_fallback": False,
                "ignore_merges": False,
                "vocab": vocab,
                "merges": [],
            },
        }
    )


async def test_byte_level_tokens_split_multibyte_characters(tmp_path: Path) -> None:
    store = AssetStore(tmp_path, auto_download=False)
    asset = Asset("synthetic", "synthetic.json", "file://unused", None, gated=False, source="test")
    store.dir.mkdir(parents=True)
    store.path(asset).write_text(_byte_level_tokenizer_json())
    adapter = HuggingFaceAdapter("test/bytes", asset, store, note="synthetic")

    result = await adapter.tokenize("hé 日")
    # h, é (2 bytes), space, 日 (3 bytes) -> 7 byte tokens
    assert result.count == 7
    assert result.tokens is not None
    spans = [(t.start, t.end, t.partial) for t in result.tokens]
    assert spans[0] == (0, 1, False)
    assert spans[1:3] == [(1, 2, True), (1, 2, True)]
    assert spans[4:] == [(3, 4, True)] * 3


async def test_gated_asset_is_reported_unavailable(tmp_path: Path) -> None:
    from app.modules.tokenization.assets import ASSETS
    from app.modules.tokenization.base import TokenizerUnavailable

    store = AssetStore(tmp_path, auto_download=True)
    adapter = HuggingFaceAdapter("meta/llama-3", ASSETS["llama-3"], store, note="")
    try:
        await adapter.tokenize("hello")
    except TokenizerUnavailable as exc:
        assert exc.code == "tokenizer_not_installed"
    else:  # pragma: no cover
        raise AssertionError("gated tokenizer must not download at request time")
