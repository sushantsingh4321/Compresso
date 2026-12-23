"""Tokenizer accuracy against independent references.

- OpenAI: IDs published in OpenAI's "How to count tokens with tiktoken" cookbook, plus a
  regression snapshot.
- Gemma 3 / Gemma 4 (Gemini): IDs produced by Google's own code paths (google-genai's
  LocalTokenizer; transformers AutoTokenizer) in separate environments, committed as fixtures.

Counts are never compared across different tokenizers.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.modules.tokenization.assets import AssetStore
from app.modules.tokenization.base import Tokenization
from app.modules.tokenization.registry import MODELS, TokenizerRegistry

FIXTURES = Path(__file__).parent / "fixtures"
CORPUS: dict[str, str] = json.loads((FIXTURES / "tokenizer_corpus.json").read_text())
REFERENCE = json.loads((FIXTURES / "tokenizer_reference.json").read_text())

# One representative model per tokenizer under test.
MODEL_FOR = {
    "openai/o200k_base": "gpt-4o",
    "openai/cl100k_base": "gpt-4",
    "google/gemma3": "gemini-2.5-flash",
    "google/gemma4": "gemini-3.5-flash",
}


@pytest.fixture(scope="module")
def registry() -> TokenizerRegistry:
    store = AssetStore(Path.home() / ".cache" / "compresso", auto_download=True)
    return TokenizerRegistry(store, anthropic_api_key=None)


async def _tokenize(registry: TokenizerRegistry, model_id: str, text: str) -> Tokenization:
    return await registry.adapter(MODELS[model_id]).tokenize(text)


@pytest.mark.parametrize(
    ("model_id", "expected"),
    [
        ("gpt-4", [83, 1609, 5963, 374, 2294, 0]),  # cl100k_base
        ("gpt-4o", [83, 8251, 2488, 382, 2212, 0]),  # o200k_base
    ],
)
async def test_openai_matches_published_cookbook_ids(
    registry: TokenizerRegistry, model_id: str, expected: list[int]
) -> None:
    result = await _tokenize(registry, model_id, "tiktoken is great!")
    assert result.tokens is not None
    assert [t.id for t in result.tokens] == expected
    assert result.count == 6


@pytest.mark.parametrize("tokenizer_id", list(MODEL_FOR))
@pytest.mark.parametrize("case", list(CORPUS))
async def test_ids_match_reference(
    registry: TokenizerRegistry, tokenizer_id: str, case: str
) -> None:
    result = await _tokenize(registry, MODEL_FOR[tokenizer_id], CORPUS[case])
    expected = REFERENCE[tokenizer_id]["ids"][case]
    assert result.count == len(expected)
    assert result.tokens is not None, "boundaries should be reconstructable for the corpus"
    assert [t.id for t in result.tokens] == expected


@pytest.mark.parametrize("tokenizer_id", list(MODEL_FOR))
@pytest.mark.parametrize("case", list(CORPUS))
async def test_boundaries_cover_text_exactly(
    registry: TokenizerRegistry, tokenizer_id: str, case: str
) -> None:
    text = CORPUS[case]
    result = await _tokenize(registry, MODEL_FOR[tokenizer_id], text)
    assert result.tokens is not None
    covered = [False] * len(text)
    prev_end = 0
    for t in result.tokens:
        assert 0 <= t.start <= t.end <= len(text)
        # Tokens are ordered; only partial tokens may share a character with a neighbour.
        assert t.start >= prev_end or t.partial
        for c in range(t.start, t.end):
            covered[c] = True
        prev_end = t.end
    assert all(covered)
    # Non-partial tokens reproduce the text between partial regions exactly.
    rebuilt = "".join(text[t.start : t.end] for t in result.tokens if not t.partial)
    whole = "".join(text[t.start : t.end] for t in result.tokens)
    if not any(t.partial for t in result.tokens):
        assert rebuilt == text == whole


async def test_special_token_strings_are_plain_text_for_openai(registry: TokenizerRegistry) -> None:
    # A user typing "<|endoftext|>" must be counted as text, not as the control token.
    result = await _tokenize(registry, "gpt-4o", "<|endoftext|>")
    assert result.count > 1


async def test_long_document(registry: TokenizerRegistry) -> None:
    text = (CORPUS["prompt_instructions"] + "\n") * 400  # ~50k characters
    for model_id in MODEL_FOR.values():
        result = await _tokenize(registry, model_id, text)
        assert result.tokens is not None
        assert result.tokens[-1].end == len(text)
